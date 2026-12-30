import {useCallback,useEffect,useState} from 'react'
import {invoke} from '@tauri-apps/api/core'
import type {Generator} from './generate'

type Trial={id:string,title:string,hint:string,job:string}
const pulls='https://github.com/TweenzY-Y/Commandos2-ModernPatch/pull/'

export function Trials({game,name,generator}:{game:string,name:string,generator:Generator}){
 const [builds,list]=useState<Trial[]>()
 const [installed,mark]=useState<string|null>(null)
 const [chosen,choose]=useState('')
 const [note,say]=useState('')
 const [error,warn]=useState('')
 const [moving,wait]=useState(false)
 const busy=moving||generator.busy
 const refresh=useCallback(async()=>{
  const found=await invoke<{builds:Trial[],installed:string|null}>('trials',{game})
  list(found.builds);mark(found.installed)
 },[game])
 useEffect(()=>{refresh().catch(e=>warn(String(e)))},[refresh])
 async function change(command:string,trial?:Trial){
  choose(trial?.id??'');warn('');say('');wait(true)
  try{
   await invoke(command,{game,id:trial?.id})
   say(trial?'Installed. Start the game.':'Your own copy is back.')
   await refresh()
  }catch(e){warn(String(e));return}
  finally{wait(false)}
  if(trial?.job)generator.run(trial.job,{game},true)
 }
 const current=builds?.find(t=>t.id===installed)
 return <section className="trials">
  <div className="warning"><strong>Test builds</strong> These are not part of ModernPatch yet. Each one is an open pull request, to try in the game before it is accepted.</div>
  <p className="target">These buttons install in <strong>{name}</strong>: <code>{game}</code></p>
  <div className="bar">
   <span>{current?`Installed: #${current.id} ${current.title}`:'No test build is installed.'}</span><span className="grow"/>
   <button disabled={busy||!installed} onClick={()=>change('restore_trial')}>Back to how it was</button>
  </div>
  {!chosen&&error&&<div role="alert">{error}</div>}
  {!chosen&&note&&<code role="status">{note}</code>}
  {builds?.map(t=>{
   const mine=chosen===t.id, making=mine&&!!t.job&&generator.job===t.job&&!moving
   return <article key={t.id} aria-current={installed===t.id}>
    <div><strong>#{t.id} {t.title}</strong><p>{t.hint}</p><small>{pulls+t.id}</small></div>
    <div className="act">
     <button className="primary" disabled={busy} onClick={()=>change('install_trial',t)}>{t.job?'Install and generate':'Install'}</button>
     {making&&generator.busy&&<button onClick={generator.stop}>Stop</button>}
     {mine&&(error||making&&generator.error)?<div role="alert">{error||generator.error}</div>:
      mine&&<code role="status">{making?generator.busy||generator.line!=='Done'?generator.line:'Done. Start the game.':t.job?'':note}</code>}
    </div>
   </article>})}
  {builds&&!builds.length&&<div className="empty">This copy of the toolkit has no test builds.</div>}
  <p className="movie-note">One at a time. Before the first one, your own copy of ModernPatch, its options and your keys are kept. “Back to how it was” deletes the whole test build, with its HD files, and returns them. Installing another one does the same first, so nothing of the previous one is left. Saved games are not touched. The ones that generate HD files download several GB the first time and need an NVIDIA card: with the processor alone they take hours.</p>
 </section>
}
