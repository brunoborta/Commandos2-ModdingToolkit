import {useState} from 'react'
import {Channel,invoke} from '@tauri-apps/api/core'

export type Source={generation:number,id:number,index:number}
type Inputs={game?:string,source?:Source}
export type Generator=ReturnType<typeof useGenerator>

// Lives in App, so changing tabs keeps the progress of the render under way.
export function useGenerator(){
 const [job,setJob]=useState('')
 const [busy,wait]=useState(false)
 const [line,report]=useState('')
 const [error,fail]=useState('')
 const [finished,finish]=useState(0)
 async function run(next:string,{game,source}:Inputs,setup:boolean){
  setJob(next);wait(true);fail('');report('Starting…')
  const progress=new Channel<string>()
  progress.onmessage=report
  try{
   await invoke('generate',{job:next,game,source:source&&[source.generation,source.id,source.index],setup,progress})
   report('Done')
   finish(n=>n+1)
  }catch(e){fail(String(e))}
  finally{wait(false)}
 }
 return {job,busy,line,error,finished,run}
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
