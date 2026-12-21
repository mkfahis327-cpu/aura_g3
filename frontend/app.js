const $ = (s) => document.querySelector(s);
let conversationId = "main";
let busy = false;

function addMessage(role, content) {
  const welcome = $(".welcome");
  if (welcome) welcome.remove();
  const node = document.createElement("article");
  node.className = "message " + role;
  const label = document.createElement("div");
  label.className = "role";
  label.textContent = role === "user" ? "YOU" : "AURA";
  const body = document.createElement("div");
  body.textContent = content;
  node.append(label, body);
  $("#messages").append(node);
  $("#messages").scrollTop = $("#messages").scrollHeight;
  return body;
}

async function loadModels() {
  try {
    const data = await fetch("/api/models").then(r => r.json());
    const select = $("#model-select");
    select.replaceChildren();
    data.models.forEach(m => {
      const option = document.createElement("option");
      option.value = m.name; option.textContent = m.name;
      select.append(option);
    });
    if (!data.models.length) select.add(new Option("No Ollama models found", ""));
    const current = await fetch("/api/models/current").then(r => r.json());
    select.value = current.model;
    $("#connection").textContent = "Ollama connected";
    $(".status-dot").classList.add("online");
  } catch {
    $("#connection").textContent = "Ollama unavailable";
  }
}

async function loadConversations() {
  const data = await fetch("/api/conversations").then(r => r.json());
  const list = $("#conversation-list");
  list.replaceChildren();
  data.conversations.forEach(c => {
    const button = document.createElement("button");
    button.className = "conversation-item" + (c.id === conversationId ? " active" : "");
    button.textContent = c.title || "New conversation";
    button.onclick = () => openConversation(c.id);
    list.append(button);
  });
}

async function openConversation(id) {
  conversationId = id;
  $("#messages").replaceChildren();
  const data = await fetch("/api/conversations/" + encodeURIComponent(id) + "/messages").then(r => r.json());
  data.messages.forEach(m => addMessage(m.role === "user" ? "user" : "assistant", m.content));
  await loadConversations();
}

async function sendMessage(message) {
  if (busy || !message.trim()) return;
  busy = true; $("#send").disabled = true;
  addMessage("user", message);
  const target = addMessage("assistant", "");
  try {
    const response = await fetch("/api/chat/stream", {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({message, conversation_id:conversationId, model:$("#model-select").value || null})
    });
    if (!response.ok) throw new Error((await response.json()).detail || "Request failed");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, {stream:true});
      const events = buffer.split("\n\n"); buffer = events.pop();
      for (const event of events) {
        const line = event.split("\n").find(x => x.startsWith("data: "));
        if (!line) continue;
        const payload = JSON.parse(line.slice(6));
        if (payload.token) target.textContent += payload.token;
        if (payload.error) throw new Error(payload.error);
      }
    }
  } catch (error) {
    target.textContent = "Error: " + error.message;
  } finally {
    busy = false; $("#send").disabled = false; await loadConversations();
  }
}

$("#chat-form").addEventListener("submit", e => {
  e.preventDefault(); const input = $("#prompt"); const message = input.value.trim();
  if (!message) return; input.value = ""; sendMessage(message);
});
$("#new-chat").addEventListener("click", async () => {
  const data = await fetch("/api/conversations", {method:"POST"}).then(r => r.json());
  await openConversation(data.id);
});
$(".suggestions").addEventListener("click", e => {
  if (e.target.tagName === "BUTTON") sendMessage(e.target.textContent);
});
$("#model-select").addEventListener("change", async e => {
  const result = await fetch("/api/models/select", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({model:e.target.value})});
  if (!result.ok) alert("Could not select that model.");
});
loadModels(); loadConversations();
