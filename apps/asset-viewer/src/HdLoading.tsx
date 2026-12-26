import {useEffect,useRef,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'

export async function menuBitmap(game:string,name:string,part:string){
 const bytes=await invoke<ArrayBuffer>('hd_menu',{game,name,part:`${part}.bmp`})
 return createImageBitmap(new Blob([bytes],{type:'image/bmp'}))
}

type Draw=(ctx:CanvasRenderingContext2D,percent:number,saving:boolean,tick:number)=>void
type Screen={w:number,h:number,draw:Draw}
const SECONDS=8

function pixels(image:ImageBitmap){
 const ctx=new OffscreenCanvas(image.width,image.height).getContext('2d')!
 ctx.drawImage(image,0,0)
 return ctx.getImageData(0,0,image.width,image.height)
}

/** Draws the same as ModernPatch does in src/loading_hd.h */
async function loadScreen(game:string,name:string):Promise<Screen>{
 const ini=new TextDecoder().decode(await invoke<ArrayBuffer>('hd_menu',{game,name,part:'layout.ini'}))
 const numbers=(key:string)=>ini.match(new RegExp(`^${key}=(.*)$`,'m'))?.[1].split(',').map(Number)??[]
 const picture=(part:string)=>menuBitmap(game,name,part)
 const [normal,hover]=await Promise.all([picture('normal'),picture('hover')])
 const size={w:normal.width,h:normal.height}
 if(name==='loading'){
  const [fuse,spark]=await Promise.all([picture('fuse'),picture('spark')])
  const [x,y]=numbers('fuse'),[sw,sh,count]=numbers('spark')
  return {...size,draw(ctx,percent,saving,tick){
   ctx.drawImage(saving?hover:normal,0,0)
   const left=Math.round(fuse.width*(100-percent)/100)
   if(left)ctx.drawImage(fuse,0,0,left,fuse.height,x,y,left,fuse.height)
   ctx.globalCompositeOperation='lighter'
   ctx.drawImage(spark,0,tick%count*sh,sw,sh,x+Math.max(left,fuse.width*20/333)-sw/2,y+fuse.height/2-sh/2,sw,sh)
   ctx.globalCompositeOperation='source-over'
  }}
 }
 const [fill,order]=await Promise.all([picture('fill'),picture('order')])
 const [x,y]=numbers('fill'),[layers]=numbers('layers')
 const grey=pixels(normal),colour=new Uint32Array(pixels(hover).data.buffer),steps=pixels(order).data
 const shown=new Uint32Array(grey.data.buffer)
 let done=0
 const original=shown.slice()
 return {...size,draw(ctx,percent){
  const layer=Math.floor(percent/Math.floor(100/(layers+1)))
  if(layer!==done)for(let i=0;i<shown.length;i++)shown[i]=steps[i*4]<=layer?colour[i]:original[i]
  done=layer
  ctx.putImageData(grey,0,0)
  const width=Math.floor(fill.width*percent/100)
  if(width)ctx.drawImage(fill,0,0,width,fill.height,x,y,width,fill.height)
 }}
}

/** A loading screen at any moment of the progress, still or moving */
export function HdLoading({game,name,title}:{game:string,name:string,title:string}){
 const [screen,setScreen]=useState<Screen>()
 const [percent,setPercent]=useState(35)
 const [playing,play]=useState(false)
 const [saving,save]=useState(false)
 const [tick,setTick]=useState(0)
 const [error,warn]=useState('')
 const canvas=useRef<HTMLCanvasElement>(null)
 useEffect(()=>{
  let alive=true
  loadScreen(game,name).then(s=>{if(alive)setScreen(s)}).catch(e=>{if(alive)warn(String(e))})
  return ()=>{alive=false}
 },[game,name])
 useEffect(()=>{
  if(!playing)return
  const step=50
  const timer=setInterval(()=>{
   setPercent(p=>p>=100?0:Math.min(100,p+step/10/SECONDS))
   setTick(t=>t+1)
  },step)
  return ()=>clearInterval(timer)
 },[playing])
 useEffect(()=>{
  const el=canvas.current
  if(!el||!screen)return
  if(el.width!==screen.w){el.width=screen.w;el.height=screen.h}
  screen.draw(el.getContext('2d')!,percent,saving,tick)
  el.dataset.ready=name
 },[screen,percent,saving,tick,name])
 return <>
  <div className="bar">
   <strong>{title}</strong><span className="grow"/>
   <button aria-pressed={playing} onClick={()=>play(!playing)}>{playing?'Pause':'Play'}</button>
   <input type="range" min={0} max={100} step={1} value={percent} aria-label="Progress"
    onChange={e=>{play(false);setPercent(+e.target.value)}}/>
   <span>{Math.floor(percent)}%</span>
   {name==='loading'&&<>
    <button aria-pressed={!saving} onClick={()=>save(false)}>Loading</button>
    <button aria-pressed={saving} onClick={()=>save(true)}>Saving</button>
   </>}
  </div>
  {error&&<div role="alert">{error}</div>}
  <div className="workspace HD"><div className="pane"><div className="stage">
   <div className="fit"><canvas ref={canvas} aria-label={title}/></div>
  </div></div></div>
 </>
}
