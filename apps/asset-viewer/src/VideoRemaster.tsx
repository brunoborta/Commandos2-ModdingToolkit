import {useEffect, useRef, useState} from 'react'
import {convertFileSrc, invoke} from '@tauri-apps/api/core'
import {GenerateButton,type Generator} from './generate'

const clips = {
 pyro: {name:'Pyro Studios', file:'DATARO.pop', method:'AnimeVideo v3', frames:400},
 history: {name:'Summer 1940', file:'DATALE00.pop', method:'Bicubic', frames:2225}
}
type Clip = keyof typeof clips
const time = (t:number) => Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')

export function VideoRemaster({game,generator}:{game:string,generator:Generator}){
 const [clip,select] = useState<Clip>('pyro')
 return <>
  <aside><strong>Opening movies</strong>
   <small>CLASSIC (2001) · STEAM</small>
   <nav>{(Object.keys(clips) as Clip[]).map(c=>
    <button key={c} aria-pressed={clip===c} onClick={()=>select(c)}>
     {clips[c].name}<code>{time(clips[c].frames/25)}</code>
    </button>)}</nav>
   <div className="movie-note"><code>DATA / WOFIP / {clips[clip].file}</code>
    <p>Drag the divider to compare full movies at 25 fps.</p>
    <p>Switch audio independently. The MKV keeps the original WMA track. The MP4 uses AAC.</p>
   </div>
  </aside>
  <section className="render">
   <div className="lab"><GenerateButton generator={generator} job={clip} label="Generate movie" game={game}/>
    <span className="grow"/>
    <GenerateButton generator={generator} job="videos" label="Install all 16 in the game" game={game}/></div>
   {/* Close the files while they are being replaced. */}
   {generator.busy&&generator.job===clip?<div className="movie-stage"><p>Generating {clips[clip].name}…</p></div>:
    <Comparison key={clip+generator.finished} clip={clip}/>}
  </section>
 </>
}

function Comparison({clip}:{clip:Clip}){
 const info=clips[clip]
 const [split,move]=useState(50)
 const [track,listen]=useState(0)
 const [playing,play]=useState(false)
 const [position,seek]=useState(0)
 const [volume,level]=useState(.75)
 const [ready,setReady]=useState(false)
 const [error,fail]=useState('')
 const original=useRef<HTMLVideoElement>(null)
 const remaster=useRef<HTMLVideoElement>(null)
 const panel=useRef<HTMLElement>(null)
 const sound=useRef<{ctx:AudioContext,gains:GainNode[],buffers:AudioBuffer[]}|null>(null)
 const duration=info.frames/25

 useEffect(()=>{
  let active=true
  const videos=[original.current!,remaster.current!]
  const ctx=new AudioContext()
  const controller=new AbortController()
  async function load(){
   const paths=await invoke<string[]>('full_movie',{clip})
   if(!active)return
   const urls=paths.map(path=>convertFileSrc(path))
   const streams=videos.map((v,i)=>new Promise<void>((resolve,reject)=>{
    v.onloadeddata=()=>resolve()
    v.onerror=()=>reject(Error('Cannot decode '+paths[i]))
    v.src=urls[i]
   }))
   const audio=urls.slice(2).map(async url=>{
    const response=await fetch(url,{signal:controller.signal})
    if(!response.ok)throw Error('Audio unavailable')
    return ctx.decodeAudioData(await response.arrayBuffer())
   })
   const [buffers]=await Promise.all([Promise.all(audio),Promise.all(streams)])
   if(!active)return
   if(buffers.some(b=>Math.abs(b.duration-duration)>.25))throw Error('Incomplete audio reference')
   const gains=buffers.map(()=>ctx.createGain())
   gains.forEach(g=>g.connect(ctx.destination))
   sound.current={ctx,gains,buffers}
   setReady(true)
  }
  load().catch(e=>{if(active)fail(String(e))})
  return ()=>{
   active=false
   controller.abort()
   sound.current=null
   void ctx.close()
   for(const v of videos){
    v.onerror=v.onloadeddata=null
    v.pause()
    v.removeAttribute('src')
    v.load()
   }
  }
 },[clip,duration])

 useEffect(()=>{
  const s=sound.current
  if(!s)return
  s.gains.forEach((g,i)=>g.gain.setTargetAtTime(i===track?volume:0,s.ctx.currentTime,.003))
 },[track,volume,ready])

 useEffect(()=>{
  const s=sound.current
  if(!playing||!s)return
  const videos=[original.current!,remaster.current!]
  let active=true, id=0
  const nodes:AudioBufferSourceNode[]=[]
  const start=position>=duration?0:position
  for(const v of videos)v.currentTime=start
  Promise.all([s.ctx.resume(),...videos.map(v=>v.play())]).then(()=>{
   if(!active)return
   // Both audio streams share one clock. Changing gains never seeks either track.
   const at=s.ctx.currentTime
   s.buffers.forEach((buffer,i)=>{
    const node=s.ctx.createBufferSource()
    node.buffer=buffer
    node.connect(s.gains[i])
    node.start(at,start)
    nodes.push(node)
   })
   const tick=()=>{
    const t=start+s.ctx.currentTime-at
    if(t>=Math.max(...s.buffers.map(b=>b.duration))){
     play(false);seek(duration);return
    }
    for(const v of videos){
     if(t<duration&&!v.seeking&&Math.abs(v.currentTime-t)>.055)v.currentTime=t
    }
    seek(Math.min(duration,t))
    id=requestAnimationFrame(tick)
   }
   tick()
  }).catch(e=>{if(active){fail(String(e));play(false)}})
  return ()=>{
   active=false
   cancelAnimationFrame(id)
   nodes.forEach(n=>{n.stop();n.disconnect()})
   videos.forEach(v=>v.pause())
  }
 },[playing])

 function jump(t:number){
  play(false)
  const target=Math.min(duration,Math.max(0,t))
  seek(target)
  original.current!.currentTime=remaster.current!.currentTime=target
 }
 const frame=Math.min(info.frames-1,Math.floor(position*25+.00001))
 return <section className="movies" ref={panel}>
  <div className="bar">
   <button onClick={()=>move(100)} aria-pressed={split===100}>Original · 640 × 480</button>
   <span className="grow"/>
   <button onClick={()=>move(50)} aria-pressed={split===50}>Split</button>
   <span className="grow"/>
   <button onClick={()=>move(0)} aria-pressed={split===0}>{info.method} · 2560 × 1920</button>
  </div>
  <div className="movie-stage">
   <div className="movie-pair" style={{visibility:ready&&!error?'visible':'hidden'}}>
    <video muted playsInline preload="auto" ref={original}/>
    <video muted playsInline preload="auto" ref={remaster} style={{clipPath:'inset(0 0 0 '+split+'%)'}}/>
    {split>0&&split<100&&<div className="split-line" style={{left:split+'%'}}/>}
    <input className="divider" aria-label="Video split" type="range" min="0" max="100"
     value={split} onChange={e=>move(+e.target.value)}/>
   </div>
   {(!ready||error)&&<p role="status">{error||'Loading full movies…'}</p>}
  </div>
  <div className="meta">
   <button disabled={!ready} onClick={()=>playing?jump(frame/25):play(true)}>{playing?'Pause':'Play'}</button>
   <button aria-label="Previous frame" disabled={!ready||!frame} onClick={()=>jump((frame-1)/25)}>←</button>
   <button aria-label="Next frame" disabled={!ready||frame===info.frames-1} onClick={()=>jump((frame+1)/25)}>→</button>
   <input type="range" aria-label="Movie time" disabled={!ready} min="0" max={info.frames} value={Math.round(position*25)} onChange={e=>jump(+e.target.value/25)}/>
   <code>{time(position)} / {time(duration)}</code>
   <button onClick={()=>document.fullscreenElement?document.exitFullscreen():panel.current?.requestFullscreen()}>Fullscreen</button>
  </div>
  <div className="bar">
   <small>AUDIO</small>
   {['Original · WMA','MP4 · AAC'].map((name,i)=>
    <button key={name} aria-pressed={track===i} onClick={()=>listen(i)}>{name}</button>)}
   <span className="grow"/>
   <button aria-pressed={volume===0} onClick={()=>level(volume?0:.75)}>{volume?'Mute':'Unmute'}</button>
   <input aria-label="Volume" type="range" min="0" max="1" step=".01" value={volume} onChange={e=>level(+e.target.value)}/>
  </div>
 </section>
}