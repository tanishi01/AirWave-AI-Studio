document.addEventListener('DOMContentLoaded',()=>{
  const all=s=>[...document.querySelectorAll(s)]
  const clamp=x=>Math.max(0,Math.min(1,x))
  let white=0
  const keys=Array.from({length:25},(_,i)=>{
    const midi=i+48, n='C C# D D# E F F# G G# A A# B'.split(' ')[i%12]
    const black=n.includes('#'), width=(black?.6:1)/15
    const x_start=black?white/15-width/2:white++/15
    return {midi,name:n+(Math.floor(midi/12)-1),freq:(440*2**((midi-69)/12)).toFixed(1),
      key_type:black?'black':'white',width,x_start}
  })
  state.keyboardLayout=keys
  renderKeyboardKeys(keys)
  const enable=()=>{audioEngine.init();audioEngine.resumeContext()}
  document.addEventListener('pointerdown',enable,{once:true})
  document.addEventListener('keydown',enable,{once:true,capture:true})
  const buttons=all('.cam'), videos=all('video.camera-img')
  let stream,tracker,frame,last=0,prev
  function label(text,busy=false){
    buttons.forEach(b=>{b.textContent=text;b.disabled=busy})
  }
  function stop(){
    cancelAnimationFrame(frame)
    stream?.getTracks().forEach(t=>t.stop())
    stream=null;state.socket?.close();state.socket=null;prediction=null
    videos.forEach(v=>v.srcObject=null)
    stopLivePiano()
    stopLiveTheremin()
    label('Start camera')
    prev=null
  }
  function tick(now){
    if(!stream)return
    frame=requestAnimationFrame(tick)
    const v=videos.find(v=>v.offsetWidth && v.readyState>=2)
    if(!v || now-last<40)return
    const start=performance.now()
    let result
    try{result=tracker.detectForVideo(v,now)}catch(e){stop();console.error(e);label('Retry camera');return}
    const hand=result.landmarks[0], p=hand?.[8], dt=(now-last)/1000
    last=now
    const c=state.calibration
    const x=p?clamp(.5+((1-p.x-c.x_min)/(c.x_max-c.x_min)-.5)*c.sensitivity):0
    const y=p?clamp((p.y-c.y_min)/(c.y_max-c.y_min)):0
    if(hand && state.socket?.readyState===1 && !state.socket.bufferedAmount && now-lastSent>120){
      state.socket.send(JSON.stringify({action:"motion",hand}))
      lastSent=now
    }
    const note=keys[Math.round(x*24)]
    const speed=p&&prev?Math.hypot(x-prev.x,y-prev.y)/dt:0
    const acceleration=prev?(speed-prev.speed)/dt:0
    const jerk=prev?(acceleration-prev.acceleration)/dt:0
    prev=p?{x,y,speed,acceleration}:null
    const pinch=p && Math.hypot(p.x-hand[4].x,p.y-hand[4].y)<.07
    handleFrameUpdate({instrument_mode:state.instrumentMode,gesture:p?(pinch?'Pinch':prediction?.gesture||'Tracking'):'No hand',
      gesture_confidence:prediction?.confidence??result.handedness[0]?.[0]?.score,
      fps:Math.max(1,Math.round(1/dt)),latency_ms:Math.ceil(performance.now()-start),
      piano_hover_note:p?note.midi:null,active_note:pinch?note:null,
      theremin:p?{x,y,freq:normXToFreq(x),amplitude:1-y}:null,
      motionscore:(p && prediction?.motionscore)||{speed:speed.toFixed(2),normalized_speed:clamp(speed/3),acceleration:acceleration.toFixed(1),
        jerk:jerk.toFixed(0),smoothness:1/(1+Math.abs(acceleration)/10)}})
  }
  buttons.forEach(b=>b.onclick=async()=>{
    if(stream)return stop()
    label('Loading camera…',true)
    try{
      if(!tracker){
        const {FilesetResolver,HandLandmarker}=await import('/vision_bundle.mjs')
        tracker=await HandLandmarker.createFromOptions(await FilesetResolver.forVisionTasks('/wasm'),{
          baseOptions:{modelAssetPath:'/hand.task'},runningMode:'VIDEO',numHands:1})
      }
      stream=await navigator.mediaDevices.getUserMedia({video:{width:640,height:480},audio:false})
      if(document.hidden)return stop()
      stream.getVideoTracks()[0].onended=stop
      videos.forEach(v=>v.srcObject=stream)
      label('Stop camera')
      connect();frame=requestAnimationFrame(tick)
    }catch(e){stop();console.error(e);label('Retry camera');alert('Camera unavailable. You can still use the keyboard or mouse.')}
  })
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
  document.querySelector('[data-view="view-welcome"]').addEventListener('click',stop)
  all('.hud-fps').forEach(e=>e.textContent='Pinch to play piano')
  all('.hud-latency').forEach(e=>e.textContent='Move to change pitch')
  let lastSent=0,prediction
  function connect(){
    if(!stream)return
    const ws=state.socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws/stream')
    ws.onmessage=e=>{prediction=JSON.parse(e.data)}
    ws.onclose=()=>{if(state.socket===ws && stream)setTimeout(()=>{if(state.socket===ws)connect()},4000)}
  }
  const rec=document.getElementById('btn-toggle-rec')
  rec.onclick=()=>{
    if(!state.isRecording){
      state.recordingEvents=[]
      state.recordingStartTime=performance.now()
      state.isRecording=true
      rec.textContent='Stop recording'
      return
    }
    state.isRecording=false
    rec.textContent='Start recording'
    const events=state.recordingEvents
    if(!events.length)return alert('Play some notes before stopping the recording.')
    const d=new Date()
    const record={id:crypto.randomUUID(),name:'Session '+d.toLocaleTimeString(),created_at:d.toLocaleDateString(),
      instrument:state.instrumentMode,events,event_count:events.length,duration:events.at(-1).timestamp.toFixed(1)}
    try{localStorage.setItem('airwave-'+record.id,JSON.stringify(record))}
    catch{alert('Browser storage full. Downloading your event file.');saveFile(new Blob([JSON.stringify(record)]),'session.json')}
    loadRecordingsList()
  }
})
function captureEvent(event){
  if(!state.isRecording)return
  const timestamp=(performance.now()-state.recordingStartTime)/1000
  if(timestamp>120 || state.recordingEvents.length>=6000){
    document.getElementById('btn-toggle-rec').click()
    alert('Recording saved at the free export limit.')
    return
  }
  state.recordingEvents.push({...event,timestamp})
}
function saveFile(blob,name){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(blob)
  a.download=name
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),60000)
}
async function downloadSession(rec,fmt){
  try{
    const res=await fetch('/api/export/'+fmt,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(rec.events)})
    if(!res.ok)throw Error()
    saveFile(await res.blob(),'AirWave.'+(fmt==='wav'?'wav':'mid'))
  }catch{alert('Export unavailable. Please retry after the free server wakes up.')}
}
async function studioRequest(path,options={}){
  if(path==='/api/calibration'){
    if(options.body)localStorage.setItem('studio-calibration',options.body)
    return Response.json(JSON.parse(localStorage.getItem('studio-calibration'))||state.calibration)
  }
  if(path==='/api/status')return Response.json({camera:{is_running:!!document.querySelector('video.camera-img')?.srcObject,is_real_camera:true}})
  if(path==='/api/recordings'){
    const recordings=Object.keys(localStorage).filter(k=>/^airwave-[a-f0-9-]{36}$/.test(k)).map(k=>JSON.parse(localStorage.getItem(k)))
    return Response.json({recordings})
  }
  if(options.method==='DELETE' && path.startsWith('/api/recordings/')){
    localStorage.removeItem('airwave-'+path.split('/').pop())
    return Response.json({})
  }
  return fetch(path,options)
}
