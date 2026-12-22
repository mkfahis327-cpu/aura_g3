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
export async function deleteConversation(id) {
  return (await request(`/api/conversations/${encodeURIComponent(id)}`, {method:"DELETE"})).json();
}
export async function getMessages(id) {
  return (await request(`/api/conversations/${encodeURIComponent(id)}/messages`)).json();
}
export async function streamChat(conversationId, message, onToken, model) {
  const response = await request("/api/chat/stream", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({conversation_id:conversationId,message,model:model || undefined})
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
// The current backend does not expose memory CRUD routes yet. Keep the UI explicit rather than faking persistence.
export async function getMemories() { throw new Error("Memory Vault API is not exposed by this backend version yet."); }
export async function searchMemories() { throw new Error("Memory search API is not exposed by this backend version yet."); }
export async function createMemory() { throw new Error("Memory creation API is not exposed by this backend version yet."); }
export async function deleteMemory() { throw new Error("Memory deletion API is not exposed by this backend version yet."); }
