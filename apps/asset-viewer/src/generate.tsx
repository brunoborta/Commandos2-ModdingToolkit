import {useRef,useState} from 'react'
import {Channel,invoke} from '@tauri-apps/api/core'

export type Source={generation:number,id:number,index:number}
export type VideoJob={name:string,process:string,mode:'sample'|'whole'|'install'}
type Inputs={game?:string,source?:Source,video?:VideoJob}
export type Generator=ReturnType<typeof useGenerator>

// Lives in App, so changing tabs keeps the progress of the render under way.
export function useGenerator(){
 const [job,setJob]=useState('')
 const [video,setVideo]=useState<VideoJob>()
 const [busy,wait]=useState(false)
 const [line,report]=useState('')
 const [error,fail]=useState('')
 const [finished,finish]=useState(0)
 const stopped=useRef(false)
 async function run(next:string,{game,source,video}:Inputs,setup:boolean){
  stopped.current=false
  setJob(next);setVideo(video);wait(true);fail('');report('Starting…')
  const progress=new Channel<string>()
  progress.onmessage=report
  try{
   await invoke('generate',{job:next,game,source:source&&[source.generation,source.id,source.index],video,setup,progress})
   report('Done')
   finish(n=>n+1)
  }catch(e){
   if(stopped.current)report('Stopped')
   else fail(String(e))
  }
  finally{wait(false)}
 }
 async function stop(){
  stopped.current=true
  await invoke('stop')
 }
 return {stop,job,video,busy,line,error,finished,run}
}

export function GenerateButton({generator,job,label,...inputs}:{generator:Generator,job:string,label:string}&Inputs){
 const [setup,install]=useState(false)
 const {busy,line,error}=generator
 const mine=generator.job===job
 return <>
  <button className="primary" disabled={busy} onClick={()=>generator.run(job,inputs,setup)}>{busy&&mine?'Generating…':label}</button>
  <label title="Downloads Python packages and the model the first time. Takes several GB.">
   <input type="checkbox" checked={setup} disabled={busy} onChange={e=>install(e.target.checked)}/> Install requirements</label>
  {mine&&error?<div role="alert">{error}</div>:
   <code role="status">{mine?line:busy?'Another render is running':''}</code>}
 </>
}
