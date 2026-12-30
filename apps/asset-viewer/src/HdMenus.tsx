import {useEffect,useRef,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import {GenerateButton,type Generator} from './generate'
import {HdLoading,menuBitmap} from './HdLoading'

const names:Record<string,string>={main:'Main Menu',options:'Options',sound:'Sound Options',game:'Game Options',
 controls:'Configure Controls',players:'Players Menu',missions:'Missions',load:'Load Game',medals:'Medals',ingame:'In Game Menu',
 'ingame-options':'Options (in a mission)','ingame-game':'Game Options (in a mission)',save:'Save Game',confirm:'Confirmation box',notice:'Notice',
 failed:'Mission Failed',completed:'Mission Completed',results:'Mission Results',congratulations:'Congratulations',
 loading:'Loading and Saving','loading-sb_nocturna':'Loading: Night of the Wolves','loading-sb':'Loading: Das Boot',
 'loading-hl':'Loading: White Death','loading-bu':'Loading: Target Burma','loading-kw':'Loading: Bridge over the River Kwai',
 'loading-is':'Loading: Guns of Savo Island','loading-pt':'Loading: The Giant in Haiphong','loading-ry':'Loading: Saving Private Smith',
 'loading-pa':'Loading: Is Paris Burning?','loading-cz':'Loading: Castle of Colditz',
 'history-sbn':'Text: Night of the Wolves','history-hl':'Text: White Death','history-bu':'Text: Target Burma',
 'history-kw':'Text: Bridge over the River Kwai','history-is':'Text: Guns of Savo Island','history-pt':'Text: The Giant in Haiphong',
 'history-ry':'Text: Saving Private Smith','history-pa':'Text: Is Paris Burning?','history-cz':'Text: Castle of Colditz',
 'photo-sbnocturna':'Photo: Night of the Wolves','photo-sb':'Photo: Das Boot','photo-hl':'Photo: White Death',
 'photo-bu':'Photo: Target Burma','photo-kw':'Photo: Bridge over the River Kwai','photo-is':'Photo: Guns of Savo Island',
 'photo-pt':'Photo: The Giant in Haiphong','photo-ry':'Photo: Saving Private Smith','photo-pa':'Photo: Is Paris Burning?',
 'photo-cz':'Photo: Castle of Colditz',
 'credits-0':'Credits 1','credits-1':'Credits 2','credits-2':'Credits 3','credits-3':'Credits 4','credits-4':'Credits 5','credits-5':'Credits 6','credits-6':'Credits 7','credits-7':'Credits 8','credits-8':'Credits 9'}

// A click anywhere leaves these: nothing in them lights up.
const still=['completed','results','congratulations']
const isStill=(name='')=>still.includes(name)||/^(history|photo|credits)-/.test(name)

export function HdMenus({game,generator}:{game:string,generator:Generator}){
 const [found,setFound]=useState<string[]>()
 const [chosen,choose]=useState('main')
 const [lit,light]=useState(false)
 const [error,warn]=useState('')
 const canvas=useRef<HTMLCanvasElement>(null)
 const name=found?.includes(chosen)?chosen:found?.[0]
 const loading=!!name?.startsWith('loading')
 const hot=lit&&!isStill(name)
 useEffect(()=>{
  let alive=true
  warn('')
  invoke<string[]>('hd_menus',{game}).then(list=>{if(alive)setFound(list)}).catch(e=>{if(alive)warn(String(e))})
  return ()=>{alive=false}
 },[game,generator.finished])
 useEffect(()=>{
  if(!name||loading)return
  let alive=true
  async function paint(){
   const image=await menuBitmap(game,name!,hot?'hover':'normal')
   const el=canvas.current
   if(alive&&el){
    el.width=image.width
    el.height=image.height
    el.getContext('2d')!.drawImage(image,0,0)
    el.dataset.ready=name+(hot?'-hot':'')
    warn('')
   }
   image.close()
  }
  paint().catch(e=>{if(alive)warn(String(e))})
  return ()=>{alive=false}
 },[game,name,hot,found,loading])
 return <>
  <aside><strong>HD menus</strong>
   <small>INSTALLED · {found?.length??0}</small>
   <nav>{found?.map(n=><button key={n} aria-pressed={n===name} onClick={()=>choose(n)}>{names[n]}</button>)}</nav>
   <div className="movie-note">
    <p>Built from your game's own art and installed for ModernPatch in Commandos2-ModernPatch\hd.</p>
    <p>ModernPatch writes the names, lists and values over these pictures.</p>
   </div>
  </aside>
  <section>
   <div className="lab"><GenerateButton generator={generator} job="menus" label="Generate all menus" game={game}/></div>
   <div className="lab"><GenerateButton generator={generator} job="pointer" label="Generate pointers" game={game}/></div>
   <div className="lab"><GenerateButton generator={generator} job="hud" label="Generate interface" game={game}/></div>
   {loading?<HdLoading key={name} game={game} name={name!} title={names[name!]}/>:<>
   <div className="bar">
    <strong>{name&&names[name]}</strong><span className="grow"/>
    {!isStill(name)&&<><button aria-pressed={!hot} onClick={()=>light(false)}>Normal</button>
    <button aria-pressed={hot} onClick={()=>light(true)}>Highlighted</button></>}
   </div>
   {error&&<div role="alert">{error}</div>}
   <div className="workspace HD"><div className="pane"><div className="stage">
    {name?<div className="fit"><canvas ref={canvas} aria-label={names[name]}/></div>:
     found&&<div className="empty">No HD menus yet. Choose Generate all menus.</div>}
   </div></div></div>
   </>}
  </section>
 </>
}
