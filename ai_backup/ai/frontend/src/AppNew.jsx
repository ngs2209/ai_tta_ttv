import { useState, useRef, useEffect } from "react";

const SERVICES = {
  llm: {
    url:   import.meta.env.VITE_LLM_URL      ?? "http://localhost:8003",
    label: "LLM",
    color: "#185FA5",
    bg:    "#E6F1FB",
    icon:  "ti-brain",
  },
  stt: {
    url:   import.meta.env.VITE_STT_URL      ?? "http://localhost:8001",
    label: "STT",
    color: "#0F6E56",
    bg:    "#E1F5EE",
    icon:  "ti-microphone",
  },
  tts: {
    url:   import.meta.env.VITE_TTS_URL      ?? "http://localhost:8002",
    label: "TTS",
    color: "#854F0B",
    bg:    "#FAEEDA",
    icon:  "ti-volume",
  },
  pipeline: {
    url:   import.meta.env.VITE_PIPELINE_URL ?? "http://localhost:8000",
    label: "IVR Full",
    color: "#534AB7",
    bg:    "#EEEDFE",
    icon:  "ti-circuit-diode",
  },
};

const SESSION_ID = "ui_test_" + Date.now();

function useAudioLevel(stream) {
  const [level, setLevel] = useState(0);
  const rafRef = useRef(null);

  useEffect(() => {
    if (!stream) { setLevel(0); return; }
    const ctx      = new AudioContext();
    const source   = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;
    source.connect(analyser);
    const data = new Uint8Array(analyser.frequencyBinCount);
    const tick = () => {
      analyser.getByteFrequencyData(data);
      const avg = data.reduce((a, b) => a + b, 0) / data.length;
      setLevel(Math.min(100, avg * 2));
      rafRef.current = requestAnimationFrame(tick);
    };
    tick();
    return () => { cancelAnimationFrame(rafRef.current); ctx.close(); };
  }, [stream]);

  return level;
}

function Avatar({ role, mode }) {
  const s = SERVICES[mode];
  if (role === "user") return (
    <div style={{ width:32,height:32,borderRadius:"50%",background:"var(--color-background-secondary,#f1efe8)",border:"0.5px solid rgba(0,0,0,0.15)",display:"flex",alignItems:"center",justifyContent:"center",flexShrink:0 }}>
      <i className="ti ti-user" style={{ fontSize:16,color:"#5f5e5a" }} />
    </div>
  );
  return (
    <div style={{ width:32,height:32,borderRadius:"50%",background:s.bg,border:`0.5px solid ${s.color}40`,display:"flex",alignItems:"center",justifyContent:"center",flexShrink:0 }}>
      <i className={`ti ${s.icon}`} style={{ fontSize:16,color:s.color }} />
    </div>
  );
}

function Bubble({ msg, mode }) {
  const isUser = msg.role === "user";
  return (
    <div style={{ display:"flex",gap:10,alignItems:"flex-start",flexDirection:isUser?"row-reverse":"row",marginBottom:18 }}>
      <Avatar role={msg.role} mode={mode} />
      <div style={{ maxWidth:"72%",display:"flex",flexDirection:"column",alignItems:isUser?"flex-end":"flex-start",gap:4 }}>
        <div style={{ background:isUser?"#E6F1FB":"#fff",border:`0.5px solid ${isUser?"#b5d4f4":"rgba(0,0,0,0.15)"}`,borderRadius:isUser?"16px 4px 16px 16px":"4px 16px 16px 16px",padding:"10px 14px",fontSize:13,color:isUser?"#0c447c":"#1a1a18",lineHeight:1.6,whiteSpace:"pre-wrap" }}>
          {msg.content}
        </div>
        {msg.meta && (
          <div style={{ display:"flex",gap:6,flexWrap:"wrap" }}>
            {msg.meta.emotion && <span style={{ fontSize:11,padding:"2px 8px",borderRadius:10,background:"#FAEEDA",color:"#633806",fontWeight:500 }}>{msg.meta.emotion}</span>}
            {msg.meta.detected_language && <span style={{ fontSize:11,padding:"2px 8px",borderRadius:10,background:"#f1efe8",color:"#5f5e5a",border:"0.5px solid rgba(0,0,0,0.15)" }}>lang: {msg.meta.detected_language}</span>}
            {msg.meta.history_length !== undefined && <span style={{ fontSize:11,padding:"2px 8px",borderRadius:10,background:"#f1efe8",color:"#5f5e5a",border:"0.5px solid rgba(0,0,0,0.15)" }}>history: {msg.meta.history_length}</span>}
            {msg.meta.faq_matches?.length > 0 && <span style={{ fontSize:11,padding:"2px 8px",borderRadius:10,background:"#E1F5EE",color:"#085041" }}>{msg.meta.faq_matches.length} FAQ match{msg.meta.faq_matches.length>1?"es":""}</span>}
            {msg.meta.transcription && <span style={{ fontSize:11,padding:"2px 8px",borderRadius:10,background:"#f1efe8",color:"#5f5e5a",border:"0.5px solid rgba(0,0,0,0.15)",maxWidth:200,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap" }}>"{msg.meta.transcription}"</span>}
          </div>
        )}
        {msg.audioUrl && <audio controls src={msg.audioUrl} style={{ marginTop:4,height:32,width:220 }} />}
        {msg.error && <span style={{ fontSize:11,color:"#791f1f" }}>{msg.error}</span>}
      </div>
    </div>
  );
}

function TypingIndicator({ mode }) {
  const s = SERVICES[mode];
  return (
    <div style={{ display:"flex",gap:10,alignItems:"flex-start",marginBottom:18 }}>
      <Avatar role="assistant" mode={mode} />
      <div style={{ background:"#fff",border:"0.5px solid rgba(0,0,0,0.15)",borderRadius:"4px 16px 16px 16px",padding:"12px 16px",display:"flex",gap:5 }}>
        {[0,1,2].map(i => <div key={i} style={{ width:6,height:6,borderRadius:"50%",background:s.color,opacity:0.5,animation:`bounce 1s ${i*0.2}s infinite` }} />)}
      </div>
    </div>
  );
}

function StatusBar({ mode }) {
  const s = SERVICES[mode];
  console.log("Checking status of", s.label, "at", s.url);
  const [status, setStatus] = useState("checking");
  useEffect(() => {
    setStatus("checking");
    fetch(`${s.url}/health`).then(r => r.ok ? setStatus("ok") : setStatus("error")).catch(() => setStatus("error"));
  }, [mode]);
  const dot = { ok:"#0F6E56", checking:"#854F0B", error:"#791F1F" }[status];
  return (
    <div style={{ display:"flex",alignItems:"center",gap:6,fontSize:11,color:"#5f5e5a" }}>
      <div style={{ width:6,height:6,borderRadius:"50%",background:dot }} />
      {s.label} — {s.url} — {status==="ok"?"online":status==="checking"?"checking...":"offline"}
    </div>
  );
}

function MicButton({ onAudio, color="#791F1F" }) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds]     = useState(0);
  const [stream, setStream]       = useState(null);
  const mediaRef  = useRef(null);
  const chunksRef = useRef([]);
  const timerRef  = useRef(null);
  const level     = useAudioLevel(stream);

  const toggle = async () => {
    if (recording) {
      mediaRef.current?.stop();
      setRecording(false);
      setStream(null);
      clearInterval(timerRef.current);
      setSeconds(0);
    } else {
      try {
        const s = await navigator.mediaDevices.getUserMedia({ audio: true });
        const mr = new MediaRecorder(s);
        chunksRef.current = [];
        mr.ondataavailable = e => chunksRef.current.push(e.data);
        mr.onstop = () => {
          const blob = new Blob(chunksRef.current, { type: "audio/webm" });
          onAudio(blob);
          s.getTracks().forEach(t => t.stop());
        };
        mr.start();
        mediaRef.current = mr;
        setStream(s);
        setRecording(true);
        setSeconds(0);
        timerRef.current = setInterval(() => setSeconds(x => x + 1), 1000);
      } catch {
        alert("Microphone access denied. Please allow mic access in your browser.");
      }
    }
  };

  const fmt = s => `${Math.floor(s/60).toString().padStart(2,"0")}:${(s%60).toString().padStart(2,"0")}`;

  return (
    <div style={{ display:"flex",flexDirection:"column",alignItems:"center",gap:4 }}>
      {recording && (
        <div style={{ display:"flex",gap:2,alignItems:"flex-end",height:18 }}>
          {Array.from({length:12}).map((_,i) => (
            <div key={i} style={{ width:3,height:4+i*1.2,borderRadius:2,background:level>(i/12)*100?(i<7?"#0F6E56":i<10?"#854F0B":"#791F1F"):"rgba(0,0,0,0.12)",transition:"background 0.05s" }} />
          ))}
        </div>
      )}
      <button onClick={toggle} aria-label={recording?"Stop recording":"Start recording"} style={{ width:44,height:44,borderRadius:"50%",border:recording?"2px solid #791F1F":"0.5px solid rgba(0,0,0,0.25)",background:recording?"#FCEBEB":"transparent",color:recording?"#791F1F":"#5f5e5a",cursor:"pointer",display:"flex",alignItems:"center",justifyContent:"center",flexShrink:0,boxShadow:recording?`0 0 0 ${4+level*0.08}px rgba(121,31,31,0.12)`:"none",transition:"box-shadow 0.1s" }}>
        <i className={`ti ${recording?"ti-player-stop-filled":"ti-microphone"}`} style={{ fontSize:20 }} />
      </button>
      {recording && <span style={{ fontSize:11,fontFamily:"monospace",color:"#791F1F",fontWeight:500 }}>● {fmt(seconds)}</span>}
    </div>
  );
}

function FileUploader({ onFile, accept, label }) {
  const ref = useRef();
  return (
    <div>
      <input ref={ref} type="file" accept={accept} style={{ display:"none" }} onChange={e => onFile(e.target.files[0])} />
      <button onClick={() => ref.current.click()} style={{ fontSize:12,padding:"6px 14px",borderRadius:8,border:"0.5px solid rgba(0,0,0,0.25)",background:"transparent",color:"#5f5e5a",cursor:"pointer",display:"flex",alignItems:"center",gap:6 }}>
        <i className="ti ti-upload" style={{ fontSize:14 }} /> {label}
      </button>
    </div>
  );
}

function LLMPanel({ messages, setMessages, loading, setLoading, sessionId }) {
  const [input, setInput] = useState("");
  const send = async () => {
    if (!input.trim() || loading) return;
    setMessages(m => [...m, { role:"user", content:input }]);
    setInput("");
    setLoading(true);
    try {
      const res  = await fetch(`${SERVICES.llm.url}/chat`, { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({ session_id:sessionId, message:input }) });
      const data = await res.json();
      setMessages(m => [...m, { role:"assistant", content:data.reply||data.detail||"No reply", meta:{ emotion:data.emotion, detected_language:data.detected_language, history_length:data.history_length, faq_matches:data.faq_matches } }]);
    } catch(e) {
      setMessages(m => [...m, { role:"assistant", content:"Service error.", error:e.message }]);
    }
    setLoading(false);
  };
  return (
    <div style={{ display:"flex",flexDirection:"column",gap:8 }}>
      <div style={{ display:"flex",gap:8 }}>
        <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key==="Enter"&&!e.shiftKey&&send()} placeholder="Type a message to test the LLM..." style={{ flex:1,fontSize:13,padding:"10px 14px",borderRadius:12,border:"0.5px solid rgba(0,0,0,0.25)",background:"#fff",color:"#1a1a18" }} />
        <button onClick={send} disabled={loading||!input.trim()} style={{ padding:"10px 16px",borderRadius:12,border:"0.5px solid #b5d4f4",background:"#E6F1FB",color:"#0c447c",cursor:"pointer",fontSize:13 }}>
          <i className="ti ti-send" />
        </button>
      </div>
      <p style={{ fontSize:11,color:"#888780" }}>Session: {sessionId} — history persists. Click Clear to reset.</p>
    </div>
  );
}

function STTPanel({ messages, setMessages, loading, setLoading }) {
  const [status, setStatus] = useState("idle");

  const transcribe = async (audioBlob) => {
    if (loading) return;
    setLoading(true);
    setStatus("processing");
    const src = audioBlob instanceof File ? audioBlob : new File([audioBlob], "recording.webm", { type:"audio/webm" });
    setMessages(m => [...m, { role:"user", content:`🎙 Audio: ${src.name} (${(src.size/1024).toFixed(1)} KB)` }]);
    try {
      const form = new FormData();
      form.append("file", src);
      form.append("language", "auto");
      form.append("decoder", "ctc");
      const res  = await fetch(`${SERVICES.stt.url}/transcribe`, { method:"POST", body:form });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setMessages(m => [...m, { role:"assistant", content:data.transcription||data.text||"No transcription returned.", meta:{ transcription:data.transcription||data.text, detected_language:data.language } }]);
    } catch(e) {
      setMessages(m => [...m, { role:"assistant", content:"STT service error.", error:e.message }]);
    }
    setLoading(false);
    setStatus("idle");
  };

  return (
    <div style={{ display:"flex",flexDirection:"column",gap:12 }}>
      <div style={{ display:"flex",gap:16,alignItems:"center" }}>
        <MicButton onAudio={blob => { setStatus("recording"); transcribe(blob); }} color="#0F6E56" />
        <div style={{ display:"flex",flexDirection:"column",gap:6 }}>
          <FileUploader accept="audio/*" label="Upload WAV / MP3" onFile={f => transcribe(f)} />
          <span style={{ fontSize:11,color:"#888780" }}>
            {status==="idle"       && "Click mic to record — language auto-detected"}
            {status==="processing" && "⏳ Transcribing..."}
          </span>
        </div>
      </div>
      <div style={{ fontSize:11,padding:"6px 10px",borderRadius:8,background:"#f1efe8",color:"#5f5e5a" }}>
        Auto-routes: <strong>English → Whisper</strong> &nbsp;|&nbsp; <strong>Tamil / Hindi / Telugu... → ai4bharat</strong>
      </div>
    </div>
  );
}

function TTSPanel({ messages, setMessages, loading, setLoading }) {
  const [input, setInput] = useState("");
  const speak = async () => {
    if (!input.trim()||loading) return;
    setMessages(m => [...m, { role:"user", content:input }]);
    setLoading(true);
    try {
      const res = await fetch(`${SERVICES.tts.url}/synthesize`, { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({ text:input }) });
      if (!res.ok) throw new Error(await res.text());
      const audioUrl = URL.createObjectURL(await res.blob());
      setMessages(m => [...m, { role:"assistant", content:"Audio synthesized — press play to listen.", audioUrl }]);
    } catch(e) {
      setMessages(m => [...m, { role:"assistant", content:"TTS service error.", error:e.message }]);
    }
    setInput("");
    setLoading(false);
  };
  return (
    <div style={{ display:"flex",gap:8 }}>
      <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key==="Enter"&&speak()} placeholder="Type text to synthesize with Piper TTS..." style={{ flex:1,fontSize:13,padding:"10px 14px",borderRadius:12,border:"0.5px solid rgba(0,0,0,0.25)",background:"#fff",color:"#1a1a18" }} />
      <button onClick={speak} disabled={loading||!input.trim()} style={{ padding:"10px 16px",borderRadius:12,border:"0.5px solid #fac775",background:"#FAEEDA",color:"#633806",cursor:"pointer",fontSize:13 }}>
        <i className="ti ti-volume" />
      </button>
    </div>
  );
}

function PipelinePanel({ messages, setMessages, loading, setLoading, sessionId }) {
  const [input, setInput] = useState("");
  const [stage, setStage] = useState("idle");

  const run = async (text, audioBlob) => {
    if (loading) return;
    setLoading(true);
    setMessages(m => [...m, { role:"user", content:text||"🎙 Voice input" }]);
    try {
      let transcript = text;
      if (audioBlob) {
        setStage("stt");
        const form = new FormData();
        form.append("file", new File([audioBlob], "recording.webm", { type:"audio/webm" }));
        form.append("language", "auto");
        form.append("decoder", "ctc");
        const sttData = await (await fetch(`${SERVICES.stt.url}/transcribe`, { method:"POST", body:form })).json();
        transcript = sttData.transcription||sttData.text;
        setMessages(m => [...m, { role:"assistant", content:`📝 STT: "${transcript}"`, meta:{ transcription:transcript, detected_language:sttData.language } }]);
      }
      setStage("llm");
      const llmData = await (await fetch(`${SERVICES.llm.url}/chat`, { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({ session_id:sessionId, message:transcript }) })).json();
      const reply   = llmData.reply;

      setStage("tts");
      const ttsRes = await fetch(`${SERVICES.tts.url}/synthesize`, { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({ text:reply }) });
      const audioUrl = ttsRes.ok ? URL.createObjectURL(await ttsRes.blob()) : null;

      setMessages(m => [...m, { role:"assistant", content:reply, audioUrl, meta:{ emotion:llmData.emotion, detected_language:llmData.detected_language, history_length:llmData.history_length, faq_matches:llmData.faq_matches } }]);
    } catch(e) {
      setMessages(m => [...m, { role:"assistant", content:"Pipeline error.", error:e.message }]);
    }
    setStage("idle");
    setInput("");
    setLoading(false);
  };

  const stageLabel = { idle:"", stt:"🎙 Transcribing...", llm:"🧠 Thinking...", tts:"🔊 Synthesizing..." };

  return (
    <div style={{ display:"flex",flexDirection:"column",gap:8 }}>
      {stage!=="idle" && <div style={{ fontSize:12,fontWeight:500,color:"#534AB7",padding:"4px 10px",borderRadius:8,background:"#EEEDFE" }}>{stageLabel[stage]}</div>}
      <div style={{ display:"flex",gap:10,alignItems:"flex-end" }}>
        <MicButton onAudio={blob => run(null, blob)} color="#534AB7" />
        <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key==="Enter"&&!e.shiftKey&&run(input)} placeholder="Type or speak — STT → LLM → TTS end to end..." style={{ flex:1,fontSize:13,padding:"10px 14px",borderRadius:12,border:"0.5px solid rgba(0,0,0,0.25)",background:"#fff",color:"#1a1a18" }} />
        <button onClick={() => run(input)} disabled={loading||!input.trim()} style={{ padding:"10px 16px",borderRadius:12,border:"0.5px solid #534AB760",background:"#EEEDFE",color:"#534AB7",cursor:"pointer",fontSize:13 }}>
          <i className="ti ti-send" />
        </button>
      </div>
      <p style={{ fontSize:11,color:"#888780" }}>Full IVR loop: voice/text → STT (auto-lang) → LLM (FAQ RAG + emotion) → Piper TTS → audio reply</p>
    </div>
  );
}

export default function App() {
  const [mode, setMode]           = useState("llm");
  const [allMessages, setAllMessages] = useState({ llm:[], stt:[], tts:[], pipeline:[] });
  const [loading, setLoading]     = useState(false);
  const bottomRef = useRef();
  const sessionId = useRef(SESSION_ID);

  const messages    = allMessages[mode];
  const setMessages = fn => setAllMessages(m => ({ ...m, [mode]: typeof fn==="function" ? fn(m[mode]) : fn }));

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior:"smooth" }); }, [allMessages, mode, loading]);

  const clearSession = async () => {
    if (mode==="llm"||mode==="pipeline") {
      await fetch(`${SERVICES.llm.url}/clear`, { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({ session_id:sessionId.current }) }).catch(()=>{});
    }
    setMessages([]);
  };

  const tabs = ["llm","stt","tts","pipeline"];

  return (
    <div style={{ display:"flex",flexDirection:"column",height:"100vh",fontFamily:"system-ui,sans-serif" }}>
      <style>{`@keyframes bounce{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}} *{box-sizing:border-box} body{margin:0;background:#f1efe8}`}</style>

      <div style={{ borderBottom:"0.5px solid rgba(0,0,0,0.15)",padding:"0 16px",display:"flex",alignItems:"center",gap:4,flexShrink:0,background:"#fff" }}>
        {tabs.map(t => {
          const s=SERVICES[t], active=mode===t;
          return (
            <button key={t} onClick={() => setMode(t)} style={{ padding:"10px 14px",fontSize:13,fontWeight:active?500:400,color:active?s.color:"#5f5e5a",background:"transparent",border:"none",borderBottom:active?`2px solid ${s.color}`:"2px solid transparent",cursor:"pointer",display:"flex",alignItems:"center",gap:6,marginBottom:-1 }}>
              <i className={`ti ${s.icon}`} style={{ fontSize:15 }} /> {s.label}
            </button>
          );
        })}
        <div style={{ marginLeft:"auto",display:"flex",alignItems:"center",gap:10 }}>
          <StatusBar mode={mode} />
          <button onClick={clearSession} style={{ background:"transparent",border:"0.5px solid rgba(0,0,0,0.15)",borderRadius:8,padding:"4px 10px",cursor:"pointer",fontSize:12,color:"#5f5e5a",display:"flex",alignItems:"center",gap:4 }}>
            <i className="ti ti-trash" style={{ fontSize:14 }} /> Clear
          </button>
        </div>
      </div>

      <div style={{ flex:1,overflowY:"auto",padding:"20px 16px",display:"flex",flexDirection:"column",background:"#f1efe8" }}>
        {messages.length===0 && (
          <div style={{ flex:1,display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"center",gap:10,color:"#888780" }}>
            <i className={`ti ${SERVICES[mode].icon}`} style={{ fontSize:40,color:SERVICES[mode].color,opacity:0.3 }} />
            <p style={{ fontSize:14,textAlign:"center",maxWidth:300 }}>
              {mode==="llm"      && "Type a message to test the LLM with FAQ RAG, emotion detection and multilingual support."}
              {mode==="stt"      && "Click the mic or upload audio. Language auto-detected — Tamil, Hindi, English and more."}
              {mode==="tts"      && "Type any text and hear it spoken by Piper TTS."}
              {mode==="pipeline" && "Full IVR loop — speak or type, get a voice reply. STT → LLM → TTS in one shot."}
            </p>
          </div>
        )}
        {messages.map((msg,i) => <Bubble key={i} msg={msg} mode={mode} />)}
        {loading && <TypingIndicator mode={mode} />}
        <div ref={bottomRef} />
      </div>

      <div style={{ borderTop:"0.5px solid rgba(0,0,0,0.15)",padding:"14px 16px",flexShrink:0,background:"#fff" }}>
        {mode==="llm"      && <LLMPanel      messages={messages} setMessages={setMessages} loading={loading} setLoading={setLoading} sessionId={sessionId.current} />}
        {mode==="stt"      && <STTPanel      messages={messages} setMessages={setMessages} loading={loading} setLoading={setLoading} />}
        {mode==="tts"      && <TTSPanel      messages={messages} setMessages={setMessages} loading={loading} setLoading={setLoading} />}
        {mode==="pipeline" && <PipelinePanel messages={messages} setMessages={setMessages} loading={loading} setLoading={setLoading} sessionId={sessionId.current} />}
      </div>
    </div>
  );
}
