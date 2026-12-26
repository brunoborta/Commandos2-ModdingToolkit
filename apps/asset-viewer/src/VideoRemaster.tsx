import {useEffect, useRef, useState} from 'react'
import {convertFileSrc, invoke} from '@tauri-apps/api/core'
import type {Generator,VideoJob} from './generate'

const names:Record<string,string>={
 DATAEI:'Eidos',DATARO:'Pyro Studios',DATALE00:'Summer 1940',
 DATALKN:'Night of the Wolves',DATALKB:'Das Boot',DATALKLL:'White Death, start',DATALKL:'White Death, end',
 DATALKU:'Target: Burma',DATALKW:'River Kwai',DATALKS:'Savo Island',DATALKT:'Haiphong',DATALKH:'Haiphong, planes',
 DATALKY:'Private Smith',DATALKZ:'Colditz',DATALKA:'Paris',DATALE01:'Ending'}
const processes:Record<string,string>={
 bicubic:'Enlarge only',anime:'AnimeVideo v3',general:'Real-ESRGAN general v3',real:'Real-ESRGAN x4plus (slow)'}
type State={sample:string[],whole:string[],installed:string[],made:string}
const time = (t:number) => Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')

export function VideoRemaster({game,generator}:{game:string,generator:Generator}){
 const [name,select]=useState('DATARO')
 const [picked,pick]=useState<Record<string,string>>({})
 const [whole,length]=useState(true)
 const [setup,require]=useState(false)
 const [state,read]=useState<State>()
 const {busy,line,error,job,video}=generator
 useEffect(()=>{
  let alive=true
  invoke<State>('videos',{game,name}).then(s=>{if(alive)read(s)}).catch(console.error)
  return ()=>{alive=false}
 },[game,name,generator.finished])
 const made:Record<string,string>=JSON.parse(state?.made??'{}')
 const process=picked[name]??made[name]??(name.startsWith('DATALE')?'bicubic':'anime')
 const ready={sample:!!state?.sample.includes(process),whole:!!state?.whole.includes(process)}
 const showWhole=ready.whole&&(whole||!ready.sample)
 const run=(mode:VideoJob['mode'])=>{
  if(mode!=='install')length(mode==='whole')
  return generator.run('video',{game,video:{name,process,mode}},setup)
 }
 const mine=job==='video'||job==='videos'
 // Close the files while they are being replaced.
 const replacing=busy&&job==='video'&&video?.name===name&&video.mode!=='install'
 return <>
  <aside><strong>Videos</strong>
   <small>CLASSIC (2001) · STEAM</small>
   <nav>{Object.keys(names).map(n=>
    <button key={n} aria-pressed={name===n} onClick={()=>select(n)}>
     {names[n]}<code title="Installed in the game">{state?.installed.includes(n)?made[n]??'HD':''}</code>
    </button>)}</nav>
   <div className="movie-note"><code>DATA / WOFIP / {name}.pop</code>
    <p>The tag is the process of the version installed in the game.</p>
    <button disabled={busy} onClick={()=>generator.run('videos',{game},setup)}>Render and install all 16</button>
   </div>
  </aside>
  <section className="render">
   <div className="lab">
    <select aria-label="Process" value={process} disabled={busy} onChange={e=>pick({...picked,[name]:e.target.value})}>
     {Object.entries(processes).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select>
    <button className="primary" disabled={busy} onClick={()=>run('sample')}>Try 5 seconds</button>
    <button className="primary" disabled={busy} onClick={()=>run('whole')}>Render whole video</button>
    <button className="primary" disabled={busy||!ready.whole} title={ready.whole?'':'Render the whole video first'}
     onClick={()=>run('install')}>Install in the game</button>
    <label title="Downloads Python packages and the model the first time. Takes several GB.">
     <input type="checkbox" checked={setup} disabled={busy} onChange={e=>require(e.target.checked)}/> Install requirements</label>
    {busy&&mine&&<button onClick={generator.stop}>Stop</button>}
    {mine&&error?<div role="alert">{error}</div>:
     <code role="status">{mine?line:busy?'Another render is running':''}</code>}
   </div>
   {replacing?<Live line={line}/>:
    ready.whole||ready.sample?<Comparison key={[name,process,showWhole,generator.finished].join()}
     name={name} process={process} sample={!showWhole}
     others={(showWhole?state!.whole:state!.sample).filter(p=>p!==process)}
     toggle={ready.whole&&ready.sample?()=>length(!showWhole):undefined}/>:
    <div className="movie-stage"><p>Choose a process, then Try 5 seconds or Render whole video.</p></div>}
  </section>
 </>
}

// Each progress line comes with a new frame.
function Live({line}:{line:string}){
 const canvas=useRef<HTMLCanvasElement>(null)
 const [shown,show]=useState(false)
 useEffect(()=>{
  if(!line.includes(' frames'))return
  let alive=true
  async function paint(){
   const bytes=await invoke<ArrayBuffer>('live_frame')
   const image=await createImageBitmap(new Blob([bytes],{type:'image/bmp'}))
   const el=canvas.current
   if(alive&&el){
    el.width=image.width
    el.height=image.height
    el.getContext('2d')!.drawImage(image,0,0)
    show(true)
   }
   image.close()
  }
  paint().catch(()=>{}) // the next line brings another one
  return ()=>{alive=false}
 },[line])
 return <>
  <div className="bar"><strong>Original</strong><span className="grow"/><code>{line}</code><span className="grow"/><strong>New</strong></div>
  <div className="movie-stage"><canvas className="live" ref={canvas} hidden={!shown} aria-label="The frame just rendered"/>
   {!shown&&<p>{line}</p>}</div>
 </>
}

function Comparison({name,process,sample,others,toggle}:
 {name:string,process:string,sample:boolean,others:string[],toggle?:()=>void}){
 const [left,compare]=useState('original')
 const [duration,last]=useState(0)
 const [size,measure]=useState([4,3])
 const [origin,note]=useState('')
 const [split,move]=useState(50)
 const [playing,play]=useState(false)
 const [position,seek]=useState(0)
 const [volume,level]=useState(.75)
 const [ready,setReady]=useState(false)
 const [error,fail]=useState('')
 const original=useRef<HTMLVideoElement>(null)
 const remaster=useRef<HTMLVideoElement>(null)
 const panel=useRef<HTMLElement>(null)
 const sound=useRef<{ctx:AudioContext,gain:GainNode,buffer:AudioBuffer}|null>(null)
 const frames=Math.round(duration*25)

 useEffect(()=>{
  let active=true
  const videos=[original.current!,remaster.current!]
  const ctx=new AudioContext()
  const controller=new AbortController()
  async function load(){
   setReady(false);play(false);fail('')
   const files=(p:string)=>invoke<string[]>('video_files',{name,sample,process:p})
   const paths=await files(process)
   if(left!=='original')paths[0]=(await files(left))[1]
   if(!active)return
   const urls=paths.map(path=>convertFileSrc(path))
   const streams=videos.map((v,i)=>new Promise<void>((resolve,reject)=>{
    v.onloadeddata=()=>resolve()
    v.onerror=()=>reject(Error('Cannot decode '+paths[i]))
    v.src=urls[i]
   }))
   const audio=fetch(urls[2],{signal:controller.signal}).then(async response=>{
    if(!response.ok)throw Error('Audio unavailable')
    return ctx.decodeAudioData(await response.arrayBuffer())
   })
   const [buffer]=await Promise.all([audio,...streams])
   if(!active)return
   const gain=ctx.createGain()
   gain.connect(ctx.destination)
   sound.current={ctx,gain,buffer}
   last(videos[1].duration)
   measure([videos[1].videoWidth,videos[1].videoHeight])
   note(videos[0].videoWidth+' × '+videos[0].videoHeight)
   for(const v of videos)v.currentTime=position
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
 },[left])

 useEffect(()=>{
  const s=sound.current
  if(!s)return
  s.gain.gain.setTargetAtTime(volume,s.ctx.currentTime,.003)
 },[volume,ready])

 useEffect(()=>{
  const s=sound.current
  if(!playing||!s)return
  const videos=[original.current!,remaster.current!]
  let active=true, id=0
  let node:AudioBufferSourceNode|undefined
  const start=position>=duration?0:position
  for(const v of videos)v.currentTime=start
  Promise.all([s.ctx.resume(),...videos.map(v=>v.play())]).then(()=>{
   if(!active)return
   // The sound's clock leads both pictures.
   const at=s.ctx.currentTime
   node=s.ctx.createBufferSource()
   node.buffer=s.buffer
   node.connect(s.gain)
   node.start(at,start)
   const tick=()=>{
    const t=start+s.ctx.currentTime-at
    if(t>=duration){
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
   node?.stop()
   node?.disconnect()
   videos.forEach(v=>v.pause())
  }
 },[playing])

 function jump(t:number){
  play(false)
  const target=Math.min(duration,Math.max(0,t))
  seek(target)
  original.current!.currentTime=remaster.current!.currentTime=target
 }
 const frame=Math.min(frames-1,Math.floor(position*25+.00001))
 return <section className="movies" ref={panel}>
  <div className="bar">
   <button onClick={()=>move(100)} aria-pressed={split===100}>Left</button>
   <select aria-label="Compare with" value={left} onChange={e=>compare(e.target.value)}>
    <option value="original">Original</option>
    {others.map(p=><option key={p} value={p}>{processes[p]}</option>)}</select>
   <code>{origin}</code>
   <span className="grow"/>
   <button onClick={()=>move(50)} aria-pressed={split===50}>Split</button>
   {toggle&&<button onClick={toggle}>{sample?'Show whole video':'Show 5 seconds'}</button>}
   <span className="grow"/>
   <button onClick={()=>move(0)} aria-pressed={split===0}>{processes[process]} · {size.join(' × ')}</button>
  </div>
  <div className="movie-stage">
   <div className="movie-pair" style={{visibility:ready&&!error?'visible':'hidden',
    aspectRatio:size.join('/'),width:`min(100cqw,${100*size[0]/size[1]}cqh)`}}>
    <video muted playsInline preload="auto" ref={original}/>
    <video muted playsInline preload="auto" ref={remaster} style={{clipPath:'inset(0 0 0 '+split+'%)'}}/>
    {split>0&&split<100&&<div className="split-line" style={{left:split+'%'}}/>}
    <input className="divider" aria-label="Video split" type="range" min="0" max="100"
     value={split} onChange={e=>move(+e.target.value)}/>
   </div>
   {(!ready||error)&&<p role="status">{error||'Loading…'}</p>}
  </div>
  <div className="meta">
   <button disabled={!ready} onClick={()=>playing?jump(frame/25):play(true)}>{playing?'Pause':'Play'}</button>
   <button aria-label="Previous frame" disabled={!ready||!frame} onClick={()=>jump((frame-1)/25)}>←</button>
   <button aria-label="Next frame" disabled={!ready||frame===frames-1} onClick={()=>jump((frame+1)/25)}>→</button>
   <input type="range" aria-label="Movie time" disabled={!ready} min="0" max={frames} value={Math.round(position*25)} onChange={e=>jump(+e.target.value/25)}/>
   <code>{time(position)} / {time(duration)}</code>
   <button onClick={()=>document.fullscreenElement?document.exitFullscreen():panel.current?.requestFullscreen()}>Fullscreen</button>
  </div>
  <div className="bar">
   <small>ORIGINAL SOUND</small>
   <span className="grow"/>
   <button aria-pressed={volume===0} onClick={()=>level(volume?0:.75)}>{volume?'Mute':'Unmute'}</button>
   <input aria-label="Volume" type="range" min="0" max="1" step=".01" value={volume} onChange={e=>level(+e.target.value)}/>
  </div>
 </section>
}