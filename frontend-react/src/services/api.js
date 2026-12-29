const API_BASE = (import.meta.env.VITE_AURA_API_URL || "").replace(/\/$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try { const body = await response.json(); message = body.detail || body.message || message; } catch {}
    throw new Error(message);
  }
  return response;
}

export async function checkBackend() {
  try { const data = await (await request("/health")).json(); return data.status === "ok" || data.status === "healthy"; }
  catch { return false; }
}
export async function getConversations() {
  const data = await (await request("/api/conversations")).json();
  return Array.isArray(data) ? data : (data.conversations || []);
}
export async function createConversation() {
  return (await request("/api/conversations", {method:"POST"})).json();
}
export async function renameConversation(id, title) {
  return (await request(`/api/conversations/${encodeURIComponent(id)}`, {
    method: "PUT", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({title}),
  })).json();
}
export async function deleteConversation(id) {
  return (await request(`/api/conversations/${encodeURIComponent(id)}`, {method:"DELETE"})).json();
}
export async function getMessages(id) {
  return (await request(`/api/conversations/${encodeURIComponent(id)}/messages`)).json();
}
export async function streamChat(conversationId, message, onToken, model, provider = "ollama") {
  const response = await request("/api/chat/stream", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({conversation_id:conversationId,message,model:model || undefined,provider})
  });
  if (!response.body) throw new Error("Streaming is not supported by this browser.");
  const reader=response.body.getReader(), decoder=new TextDecoder();
  let buffer="", completed=false;
  try {
    while (true) {
      const {value,done}=await reader.read();
      if(done) break;
      buffer+=decoder.decode(value,{stream:true});
      const events=buffer.split("\n\n"); buffer=events.pop();
      for(const event of events) {
        const line=event.split("\n").find(item=>item.startsWith("data:"));
        if(!line) continue;
        const payload=JSON.parse(line.slice(5).trim());
        if(typeof payload.token==="string") onToken(payload.token);
        if(payload.done) completed=true;
        if(payload.error) throw new Error(payload.error);
      }
    }
    if(buffer.trim()) {
      const line=buffer.split("\n").find(item=>item.startsWith("data:"));
      if(line) { const payload=JSON.parse(line.slice(5).trim()); if(payload.token) onToken(payload.token); if(payload.done) completed=true; if(payload.error) throw new Error(payload.error); }
    }
    if(!completed) throw new Error("AURA stream ended before completion.");
  } finally { reader.releaseLock(); }
}
export async function getProviders() {
  return (await request("/api/providers/catalog")).json();
}
export async function getModels() {
  const [modelData,current] = await Promise.all([
    request("/api/models").then(r=>r.json()),
    request("/api/models/current").then(r=>r.json())
  ]);
  return {models:(modelData.models||[]).map(item=>typeof item==="string"?item:item.name).filter(Boolean),active_model:current.model};
}
export async function selectModel(modelName) {
  const data=await (await request("/api/models/select",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({model:modelName})})).json();
  return {active_model:data.model};
}
export async function getMemories(category = null, source = null) {
  const params = new URLSearchParams();
  if (category) params.set("category", category);
  if (source) params.set("source", source);
  return (await request(`/api/memories?${params.toString()}`)).json();
}
export async function searchMemories(query, category = null, source = null) {
  const params = new URLSearchParams({q: query});
  if (category) params.set("category", category);
  if (source) params.set("source", source);
  return (await request(`/api/memories/search?${params.toString()}`)).json();
}
export async function createMemory(memory) {
  return (await request("/api/memories", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(memory)})).json();
}
export async function updateMemory(id, changes) {
  return (await request(`/api/memories/${encodeURIComponent(id)}`, {method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(changes)})).json();
}
export async function deleteMemory(id) {
  return (await request(`/api/memories/${encodeURIComponent(id)}`, {method:"DELETE"})).json();
}

export async function getMemorySettings() {
  return (await request("/api/memories/settings")).json();
}
export async function updateMemorySettings(settings) {
  return (await request("/api/memories/settings", {
    method: "PUT",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(settings),
  })).json();
}


// Vision source controls. Camera access is initiated only by an explicit user action.
export async function startVisionSource(source, options = {}) {
  if (source === "usb") {
    const index = Number.isInteger(options.cameraIndex) ? options.cameraIndex : 0;
    return (await request(`/api/vision/usb/start?camera_index=${index}`, {method:"POST"})).json();
  }
  return (await request("/api/vision/ip/start", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({uri:options.uri || ""}),
  })).json();
}
export async function getVisionFrame(source) {
  const path = source === "usb" ? "/api/vision/usb/frame" : "/api/vision/ip/frame";
  return (await request(path)).json();
}
export async function stopVisionSource(source) {
  const path = source === "usb" ? "/api/vision/usb/stop" : "/api/vision/ip/stop";
  return (await request(path,{method:"POST"})).json();
}
export async function getVisionSourceStatus(source) {
  const path = source === "usb" ? "/api/vision/usb/status" : "/api/vision/ip/status";
  return (await request(path)).json();
}


// Real-time object detection controls and frame submission.
export async function startVisionDetection() {
  return (await request("/api/vision/realtime/start", {method:"POST"})).json();
}
export async function submitVisionDetectionFrame(jpegBase64) {
  const binary = atob(jpegBase64);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  const form = new FormData();
  form.append("file", new Blob([bytes], {type:"image/jpeg"}), "camera-frame.jpg");
  return (await request("/api/vision/realtime/frame", {method:"POST", body:form})).json();
}
export async function getLatestVisionDetection() {
  return (await request("/api/vision/realtime/latest")).json();
}
export async function getVisionDetectionStatus() {
  return (await request("/api/vision/realtime/status")).json();
}
export async function stopVisionDetection() {
  return (await request("/api/vision/realtime/stop", {method:"POST"})).json();
}


// Face detection requires explicit per-frame consent and never invokes recognition.
export async function detectFaces(jpegBase64, consent = false) {
  const binary = atob(jpegBase64);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  const form = new FormData();
  form.append("file", new Blob([bytes], {type:"image/jpeg"}), "camera-frame.jpg");
  form.append("consent", consent ? "true" : "false");
  return (await request("/api/vision/faces/detect", {method:"POST", body:form})).json();
}
export async function getFaceDetectionStatus() {
  return (await request("/api/vision/faces/status")).json();
}

// Pose estimation is explicitly user-initiated; frames are processed in memory.
export async function detectPose(jpegBase64, consent = false) {
  const binary = atob(jpegBase64);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  const form = new FormData();
  form.append("file", new Blob([bytes], {type:"image/jpeg"}), "camera-frame.jpg");
  form.append("consent", consent ? "true" : "false");
  return (await request("/api/vision/pose/detect", {method:"POST", body:form})).json();
}
export async function getPoseDetectionStatus() {
  return (await request("/api/vision/pose/status")).json();
}


// Hand landmarks require explicit per-frame consent; images are processed in memory.
export async function detectHands(jpegBase64, consent = false) {
  const binary = atob(jpegBase64);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  const form = new FormData();
  form.append("file", new Blob([bytes], {type:"image/jpeg"}), "camera-frame.jpg");
  form.append("consent", consent ? "true" : "false");
  return (await request("/api/vision/hands/detect", {method:"POST", body:form})).json();
}
export async function getHandDetectionStatus() {
  return (await request("/api/vision/hands/status")).json();
}


// Compose current vision observations into a scene summary and world entities.
export async function understandVisionScene(scene) {
  return (await request("/api/vision/scene/understand", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(scene),
  })).json();
}
