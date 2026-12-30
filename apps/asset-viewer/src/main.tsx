import {useEffect,useRef,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {invoke} from '@tauri-apps/api/core'
import {open} from '@tauri-apps/plugin-dialog'
import './styles.css'
import {menuPreview,composite} from './menuPreview'
import {GenerateButton,useGenerator,type Source} from './generate'
import {HdMenus} from './HdMenus'
import {Trials} from './Trials'

type Entry={path:string,size:number,id:number}
type Frame={name:string,width:number,height:number,palette:number,compression:number,x:number,y:number}
const label=(s:string)=>s.split('/').pop()!
type Game={name:string,path:string}
const tabs={assets:'Assets',movies:'Video Remaster',menus:'HD Menus',trials:'Test PRs'}
const pad=(n:number)=>String(n).padStart(2,'0')

const methods:Record<string,string>={original:'Original',bicubic:'Bicubic',real:'Real-ESRGAN',swinir:'SwinIR',ultra:'UltraSharp',
 redesign:'HD redesign','redesign-hover':'HD redesign (hover)'}
const isRedesign=(method:string)=>method.startsWith('redesign')
// Redesigned menus are 1920 x 1080. Centre the 4:3 source in the same frame so both sides line up.
const WIDE={width:1920,height:1080}
function Picture({source,frame,thumb=false,hd=0,method='original',hash='',wide=false,videoLabels=false}:{
 source:Source,frame:Frame,thumb?:boolean,hd?:0|1080|1920|2160,method?:string,hash?:string,wide?:boolean,videoLabels?:boolean
}){
 const ref=useRef<HTMLCanvasElement>(null)
 const [error,setError]=useState('')
 const {generation,id,index}=source
 useEffect(()=>{
  let alive=true
  const el=ref.current!
  setError('')
  async function paint(){
   const data=await invoke<ArrayBuffer>('pixels',{generation,id,index})
   if(!alive)return
   const raw=new ImageData(new Uint8ClampedArray(data),frame.width,frame.height)
   if(wide){
    const image=isRedesign(method)
     ?await createImageBitmap(new Blob([await invoke<ArrayBuffer>('prediction',{hash,model:method})],{type:'image/png'}))
     :await createImageBitmap(method==='original'?raw:menuPreview(raw,1080))
    try{
     if(!alive)return
     el.width=WIDE.width
     el.height=WIDE.height
     const ctx=el.getContext('2d')!
     const width=isRedesign(method)?WIDE.width:WIDE.height*4/3
     ctx.imageSmoothingEnabled=method!=='original'
     ctx.fillRect(0,0,WIDE.width,WIDE.height)
     ctx.drawImage(image,(WIDE.width-width)/2,0,width,WIDE.height)
     el.dataset.ready=method
    }finally{image.close()}
    return
   }
   if(hd){
    const preview=menuPreview(raw,hd)
    el.width=preview.width
    el.height=preview.height
    const ctx=el.getContext('2d')!
    if(method==='bicubic')ctx.putImageData(preview,0,0)
    else{
     const bytes=await invoke<ArrayBuffer>('prediction',{hash,model:method})
     if(!alive)return
     const image=await createImageBitmap(new Blob([bytes],{type:'image/png'}))
     try{if(alive)composite(ctx,raw,preview,image,videoLabels)}finally{image.close()}
    }
    if(alive)el.dataset.ready=method
    return
   }
   const scale=thumb?Math.min(1,148/frame.width,100/frame.height):1
   el.width=Math.max(1,Math.round(frame.width*scale))
   el.height=Math.max(1,Math.round(frame.height*scale))
   const ctx=el.getContext('2d')!
   if(scale===1)ctx.putImageData(raw,0,0)
   else{
    const img=await createImageBitmap(raw)
    if(alive)ctx.drawImage(img,0,0,el.width,el.height)
    img.close()
   }
  }
  const run=()=>paint().catch(e=>{if(alive)setError(String(e))})
  const observer=new IntersectionObserver(items=>{
   if(items.some(i=>i.isIntersecting)){observer.disconnect();run()}
  })
  observer.observe(el)
  return ()=>{alive=false;observer.disconnect()}
 },[generation,id,index,frame,thumb,hd,method,hash,wide,videoLabels])
 return error?<span role="alert">{error}</span>:<canvas ref={ref} aria-label={frame.name}/>
}

const videoOptions=(entry:Entry)=>entry.path.toUpperCase()==='DATA/MENUS/VIDEOOPTS.GRL'
const views=['Original','HD','Compare'] as const
import {VideoRemaster} from './VideoRemaster'
function App(){
 const [tab,show]=useState<keyof typeof tabs>('assets')
 const [game,setGame]=useState('')
 const [games,setGames]=useState<Game[]>([])
 const [searched,setSearched]=useState(false)
 const generator=useGenerator()
 const [upscale,setUpscale]=useState('real')
 const [mode,setMode]=useState<'Original'|'HD'|'Compare'>('Compare')
 const [archive,setArchive]=useState('')
 const [generation,setGeneration]=useState(0)
 const [entries,setEntries]=useState<Entry[]>([])
 const [entry,choose]=useState<Entry>()
 const [frames,setFrames]=useState<Frame[]>([])
 const [index,select]=useState(0)
 const [query,search]=useState('')
 const [menus,onlyMenus]=useState(true)
 const [zoom,setZoom]=useState(0)
 const [grid,toggle]=useState(true)
 const [error,warn]=useState('')
 const [busy,wait]=useState(false)
 const workspace=useRef<HTMLDivElement>(null)
 const f=frames[index]
 const [height,setHeight]=useState<1080|1920|2160>(1920)
 const supported=entry?.path.includes('/MENUS/') && f?.width===640 && f.height===480
 const hdSize=(height*4/3)+' × '+height
 const [ai,setAi]=useState<{key:string,hash:string,models:string[]}>()
 const [left,setLeft]=useState('bicubic')
 const [right,setRight]=useState('real')
 const [wipe,setWipe]=useState(true)
 const [split,move]=useState(50)
 const key=generation+'-'+entry?.id+'-'+index
 const isVideo=!!(supported&&entry&&videoOptions(entry)&&index===0&&f.name.toUpperCase()==='VIDEOOPTS')
 useEffect(()=>{
  if(!supported||!entry)return
  let alive=true
  async function check(id:number){
   const raw=await invoke<ArrayBuffer>('pixels',{generation,id,index})
   const digest=await crypto.subtle.digest('SHA-256',raw)
   const hash=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('')
   const models=await invoke<string[]>('available',{hash})
   if(alive)setAi({key,hash,models})
  }
  check(entry.id).catch(e=>{if(alive)warn(String(e))})
  return ()=>{alive=false}
 },[key,supported,generator.finished])
 const cache=supported&&ai?.key===key?ai:undefined
 const models=cache?.models??[]
 const options=['original','bicubic',...models]
 const a=models.length&&options.includes(left)?left:'original'
 const b=models.includes(right)||right==='bicubic'?right:models[0]??'bicubic'
 const view=supported?mode:"Original"
 const wide=view!=='Original'&&(isRedesign(b)||(view==='Compare'&&isRedesign(a)))
 const slider=view==='Compare'&&wipe&&models.length>0
 const visible=entries.filter(e=>(!menus||e.path.includes('/MENUS/'))&&e.path.toLowerCase().includes(query.toLowerCase()))
 async function load(path:string){
  wait(true);warn('')
  try{
   const [gen,title,items]=await invoke<[number,string,Entry[]]>('load',{path})
   const list=items.map((e,id)=>({...e,id})).filter(e=>/\.grl$/i.test(e.path))
   setGeneration(gen);setArchive(title);setEntries(list)
   onlyMenus(list.some(e=>e.path.includes('/MENUS/')));search('')
   choose(list.find(e=>e.path.toUpperCase()==='DATA/MENUS/OPTIONS.GRL')??list.find(videoOptions)??list[0]);setMode('Compare')
   setFrames([]);select(0)
   if(!list.length)warn('This archive has no GRL images.')
  }catch(e){warn(String(e))}
  finally{wait(false)}
 }
 async function browse(){
  try{
   const path=await open({multiple:false,filters:[{name:'Commandos 2 archives',extensions:['pck']}]})
   if(path){useGame(path.replace(/[\\/][^\\/]+$/,''));await load(path)}
  }catch(e){warn(String(e))}
 }
 async function chooseGame(){
  try{
   const path=await open({directory:true,defaultPath:game||undefined})
   if(path)useGame(path)
  }catch(e){warn(String(e))}
 }
 async function savePng(){
  // In Compare the last picture is the one on the right.
  const picture=[...workspace.current!.querySelectorAll('canvas')].pop()
  try{
   const blob=await new Promise<Blob|null>(done=>picture?picture.toBlob(done):done(null))
   if(!blob||!f||!entry)return
   const name=[label(entry.path).replace(/\.grl$/i,''),f.name,view==='Original'?'original':b].join('-')
   await invoke('save_png',await blob.arrayBuffer(),{headers:{'x-image-name':name.replace(/[^\w-]+/g,'_')}})
  }catch(e){warn(String(e))}
 }
 // The last folder used, or the first copy found.
 async function findGame(){
  try{
   const found=await invoke<Game[]>('games')
   const last=localStorage.getItem('game')??''
   const path=last&&await invoke<boolean>('has_game',{path:last})?last:found[0]?.path??''
   setGames(found);setGame(path)
   if(path)await load(path+'\\DATA.PCK')
  }catch(e){warn(String(e))}
  finally{setSearched(true)}
 }
 function useGame(path:string){setGame(path);localStorage.setItem('game',path)}
 const known=games.some(g=>g.path===game)||!game?games:[...games,{name:'Chosen folder',path:game}]
 useEffect(()=>{void findGame()},[])
 useEffect(()=>{
  if(!entry)return
  document.querySelector("nav [aria-pressed=true]")?.scrollIntoView({block:"nearest"})
  let alive=true
  warn('');select(0);setFrames([]);setZoom(0)
  invoke<Frame[]>('frames',{generation,id:entry.id}).then(result=>{
   if(alive){setFrames(result);if(!result.length)warn('Empty gallery')}
  }).catch(e=>{if(alive)warn(String(e))})
  return ()=>{alive=false}
 },[entry,generation])
 useEffect(()=>{
  document.querySelector('.strip [aria-pressed=true]')?.scrollIntoView({block:'nearest',inline:'nearest'})
  workspace.current?.querySelectorAll('.stage').forEach(el=>el.scrollTo(0,0))
 },[index,entry,zoom,view])
 const go=(i:number)=>{if(i>=0&&i<frames.length)select(i)}

 return <main onKeyDown={e=>{
  if(tab!=='assets' || e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement)return
  if(e.key==='ArrowRight')go(index+1)
  if(e.key==='ArrowLeft')go(index-1)
 }}>
 <header><div className="badge">C2</div><strong>ASSET VIEWER</strong><small>CLASSIC (2001) EDITION</small>
 {(Object.keys(tabs) as (keyof typeof tabs)[]).map(t=><button key={t} aria-pressed={tab===t} onClick={()=>show(t)}>{tabs[t]}</button>)}
 <span className="grow"/>{tab!=='assets'?<>{game&&<select className="folder" aria-label="Game" title={game} disabled={generator.busy} value={game}
  onChange={e=>useGame(e.target.value)}>{known.map(g=><option key={g.path} value={g.path}>{g.name} · {g.path}</option>)}</select>}
 <button disabled={generator.busy} onClick={chooseGame}>Game folder…</button></>:<><code>{archive} {generation>0&&' / '+entries.length+' GRL'}</code>

 <button className="primary" disabled={busy} onClick={browse}>Open archive…</button></>}</header>
 {tab!=='assets'&&!game?<div className="empty">{searched&&<><p>Commandos 2 was not found in Steam or GOG.</p>
 <button className="primary" onClick={chooseGame}>Choose the game folder</button></>}</div>:tab==='movies'?<VideoRemaster game={game} generator={generator}/>:tab==='menus'?<HdMenus game={game} generator={generator}/>:tab==='trials'?<Trials game={game} name={known.find(g=>g.path===game)?.name??''} generator={generator}/>:<><aside><strong>Archive files</strong><div className="tabs">{['Menus','All GRL'].map((t,i)=><button key={t} aria-pressed={menus===(i===0)} onClick={()=>onlyMenus(!i)}>{t}</button>)}</div>
 <input aria-label="Filter by path" value={query} onChange={e=>search(e.target.value)} placeholder="Search archive…"/>
 <small>GALLERIES · {visible.length}</small>
 <nav>{visible.map(e=><button key={e.id} title={e.path} aria-pressed={e.id===entry?.id} onClick={()=>{if(e!==entry){setFrames([]);select(0);choose(e)}}}>
 <span>{label(e.path)}</span><code>{Math.ceil(e.size/1024)} K</code></button>)}
 {!visible.length&&<p>No galleries found</p>}</nav></aside>
 <section>
 <div className="bar">
 <code title={entry?.path}>{entry?.path??'NO ARCHIVE'}</code>
 <span className="grow"/>
 {view!=='Original'&&!wide&&<select aria-label="Preview height" value={height} onChange={e=>setHeight(Number(e.target.value) as 1080|1920|2160)}>
 <option value="1080">1080p · 4:3</option><option value="1920">1920p · 4×</option><option value="2160">2160p · 4:3</option>
 </select>}
 <button aria-pressed={grid} onClick={()=>toggle(!grid)}>Grid</button>
 {[0,1,2,4].map(z=><button key={z} aria-pressed={zoom===z} onClick={()=>setZoom(z)}>{z?z+'×':'Fit'}</button>)}
 </div>
 <div className="viewbar">
 <div role="tablist" aria-label="Image view" onKeyDown={e=>{
  if(!['ArrowLeft','ArrowRight'].includes(e.key))return
  e.stopPropagation()
  if(!supported)return
  const next=views[(views.indexOf(view)+(e.key==='ArrowRight'?1:2))%3]
  setMode(next)
  document.getElementById('tab-'+next)?.focus()
 }}>
 {views.map(v=><button role="tab" id={'tab-'+v} aria-controls="image-panel" key={v}
 aria-selected={v===view} tabIndex={v===view?0:-1} disabled={v!=='Original'&&!supported}
 onClick={()=>setMode(v)}>{v}</button>)}
 </div>
 <span>{supported?(view==='Original'?'Original artwork from the archive':'Local preview · Game unchanged'):f?'HD requires a 640 × 480 menu layer':''}</span>
 </div>
 {view!=='Original'&&models.length>0&&<div className="lab">
 {view==='Compare'&&<><select aria-label="Left method" value={a} onChange={e=>setLeft(e.target.value)}>
 {options.map(m=><option key={m} value={m}>{methods[m]}</option>)}</select>
 <span>vs</span></>}
 <select aria-label="Right method" value={b} onChange={e=>setRight(e.target.value)}>
 {options.slice(1).map(m=><option key={m} value={m}>{methods[m]}</option>)}</select>
 <span className="grow"/>
 {view==='Compare'&&<>
 <button aria-pressed={!slider} onClick={()=>setWipe(false)}>Side by side</button>
 <button aria-pressed={slider} onClick={()=>setWipe(true)}>Slider</button>
 </>}
 </div>}
 {view!=='Original'&&entry&&<div className="lab">
 <select aria-label="Upscale model" value={upscale} onChange={e=>setUpscale(e.target.value)}>
 {['real','swinir','ultra'].map(m=><option key={m} value={m}>{methods[m]}</option>)}</select>
 <GenerateButton generator={generator} job={upscale} label="Generate preview" source={{generation,id:entry.id,index}}/>
 </div>}
 {error&&<div role="alert">{error}</div>}
 <div ref={workspace} className={'workspace '+view+(slider?' wipe':'')} role="tabpanel" id="image-panel" aria-labelledby={'tab-'+view}>
 {(view==='Compare'?[false,true]:[view==='HD']).map(hd=>
 <div className="pane" key={String(hd)} style={slider?{clipPath:hd?`inset(0 0 0 ${split}%)`:`inset(0 ${100-split}% 0 0)`}:undefined}>
 {view!=='Original'&&!slider&&<div className="caption">{methods[hd?b:a]} <code>{(hd?b:a)==='original'?'640 × 480':isRedesign(hd?b:a)?'1920 × 1080':wide?'1440 × 1080':hdSize}</code></div>}
 <div className={'stage '+(grid?'grid':'')} onScroll={e=>{
  if(view!=='Compare')return
  const current=e.currentTarget
  const other=workspace.current?.querySelectorAll<HTMLElement>('.stage')[hd?0:1]
  if(other && (current.scrollTop!==other.scrollTop||current.scrollLeft!==other.scrollLeft))
    other.scrollTo(current.scrollLeft,current.scrollTop)
 }}>
 {f&&entry?<div className={zoom?'fixed':'fit'} style={zoom?{width:wide?f.height*zoom*16/9:f.width*zoom,height:f.height*zoom}:{}}>
 <Picture key={key+'-'+(hd?b:a)+'-'+height+'-'+wide} source={{generation,id:entry.id,index}} frame={f}
 method={view==='Original'?'original':hd?b:a} hash={cache?.hash} wide={wide} videoLabels={isVideo} hd={view==='Original'||(!hd&&a==='original')?0:height}/></div>:
 <div className="empty">{busy||entry?'Reading gallery…':<button className="primary" onClick={browse}>Choose a PCK file</button>}</div>}
 </div></div>)}
 {slider&&<>
 <div className="split-line" style={{left:split+'%'}}/>
 <input type="range" min="0" max="100" aria-label="Comparison split" className="divider" value={split} onChange={e=>move(Number(e.target.value))}/>
 </>}
 </div>
 <div className="meta"><small>SOURCE</small><strong>{f?.name}</strong>{f&&<><code>{f.width} × {f.height}</code><code>PAL {pad(f.palette)}</code><code>RLE {f.compression}</code><code>XY {f.x}, {f.y}</code></>}
 <span className="grow"/><button disabled={!f} onClick={savePng}>Save PNG…</button><button aria-label="Previous image" disabled={!index} onClick={()=>go(index-1)}>←</button><code>{pad(f?index+1:0)} / {pad(frames.length)}</code><button aria-label="Next image" disabled={index>=frames.length-1} onClick={()=>go(index+1)}>→</button></div>
 <div className="strip" aria-label="Images in selected file">{entry&&frames.map((frame,i)=><button key={entry.id+'-'+i} title={frame.name} aria-pressed={i===index} onClick={()=>select(i)}>
 <div><Picture thumb frame={frame} source={{generation,id:entry.id,index:i}}/></div><span>{entry.path.includes('/MENUS/')&&frame.width===640&&frame.height===480?'HD · ':pad(i+1)+'　'}{frame.name}</span></button>)}</div>
 </section></>}</main>
}
createRoot(document.getElementById('root')!).render(<App/>)