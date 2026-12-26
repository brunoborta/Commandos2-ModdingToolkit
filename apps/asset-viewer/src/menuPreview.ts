// Display-only resampling of 640 x 480 menu layers. Never write into source data.
// The menu labels include exact magenta, yellow and intermediate palette values.
// Until the runtime composition is known, keep these samples and alpha edges discrete.
function protectedSample(src:Uint8ClampedArray, i:number){
 return src[i+3]!==255 || (src[i]===255 && src[i+1]+src[i+2]===255)
}

// Catmull-Rom along one axis. Clamp to the two central samples to avoid halos.
// Both passes use pixel centers, including at the non-integer 2.25x and 4.5x scales.
function stretch(input:ImageData, target:number, horizontal:boolean){
 const {width:w,height:h,data:src}=input
 const output=new ImageData(horizontal?target:w,horizontal?h:target)
 const dst=output.data
 const count=horizontal?w:h
 const lines=horizontal?h:w
 const step=horizontal?4:w*4
 const rowIn=horizontal?w*4:4
 const rowOut=horizontal?target*4:4
 const flags=new Uint8Array(w*h)
 for(let i=0;i<flags.length;i++)flags[i]=Number(protectedSample(src,i*4))
 for(let pos=0;pos<target;pos++){
  const coord=Math.min(count-1,Math.max(0,(pos+.5)*count/target-.5))
  const left=Math.floor(coord)
  const t=coord-left
  const wa=-.5*t*(1-t)*(1-t),wd=-.5*t*t*(1-t)
  const wb=1-2.5*t*t+1.5*t*t*t,wc=1-wa-wb-wd
  const prev=left?step:0
  const next=left<count-1?step:0
  const last=left<count-2?step:0
  for(let line=0;line<lines;line++){
   const b=line*rowIn+left*step,c=b+next,o=line*rowOut+pos*step
   if(flags[b>>2]||flags[c>>2]){
    const pick=t<.5?b:c
    for(let k=0;k<4;k++)dst[o+k]=src[pick+k]
    continue
   }
   const a=flags[(b-prev)>>2]?b:b-prev
   const d=flags[(c+last)>>2]?c:c+last
   for(let k=0;k<3;k++){
    const p=src[b+k],q=src[c+k]
    const v=wa*src[a+k]+wb*p+wc*q+wd*src[d+k]
    dst[o+k]=Math.min(Math.max(p,q),Math.max(Math.min(p,q),v))
   }
   dst[o+3]=255
  }
 }
 return output
}
export function menuPreview(source:ImageData,height:1080|1920|2160){
 return stretch(stretch(source,height*4/3,true),height,false)
}
// Preserve label colors and the surrounding edge pixels. With videoLabels also the
// label rectangles and menu rails of the classic VIDEOOPTS 640x480 background.
export function composite(ctx:CanvasRenderingContext2D, original:ImageData, base:ImageData, bitmap:ImageBitmap, videoLabels:boolean){
 const {width:w,height:h}=base
 ctx.imageSmoothingEnabled=true
 ctx.imageSmoothingQuality='high'
 ctx.drawImage(bitmap,0,0,w,h)
 const result=ctx.getImageData(0,0,w,h)
 const labels=new Uint8Array(640*480)
 for(let i=0;i<labels.length;i++){
  const x=i%640,y=Math.floor(i/640)
  if(protectedSample(original.data,4*i) || (videoLabels&&((x>=28&&x<=618&&y>=8&&y<=91)
   || (x>=12&&x<540&&((y>=116&&y<=157)||(y>=191&&y<=230)))))) labels[i]=1
 }
 // A small feather outside protected areas avoids visible rectangular seams.
 const blends=labels.slice()
 for(let i=0;i<labels.length;i++) if(labels[i]){
  blends[i]=5
  const x=i%640
  for(let dy=-4;dy<=4;dy++)for(let dx=-4;dx<=4;dx++){
   const j=i+dy*640+dx
   if(x+dx<0||x+dx>=640||j<0||j>=labels.length)continue
   blends[j]=Math.max(blends[j],5-Math.max(Math.abs(dx),Math.abs(dy)))
  }
 }
 for(let y=0;y<h;y++){
  const row=640*Math.floor((y+.5)*480/h)
  for(let x=0;x<w;x++){
   const i=(y*w+x)*4
   const mix=blends[row+Math.floor((x+.5)*640/w)]/5
   if(mix)for(let k=i;k<i+4;k++)result.data[k]+=mix*(base.data[k]-result.data[k])
  }
 }
 ctx.putImageData(result,0,0)
}