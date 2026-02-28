from datetime import datetime
from typing import Dict
import re

from fastapi import FastAPI, HTTPException, Query, Body                             #thư mục api
from fastapi.responses import HTMLResponse                                          #thư mục ai tự động trả lời
from pydantic import BaseModel                                                      #thư mục cấu hình
from sqlalchemy import create_engine, Column, Integer, String, DateTime, extract    #thư mục lõi
from sqlalchemy.orm import declarative_base, sessionmaker                           #hỗ trợ lõi

#python -m uvicorn api:app --reload --port 8000                                   #mở sever

# ================== CẤU HÌNH ==================
APP_TOKEN = "FAMILY123"                                                             #token riêng của từng máy chủ update sau

# ================== APP ==================                                         #test sever
app = FastAPI(title="Family Expense API") 
@app.get("/test")
def test():
    return {"ok": True}

# ================== DATABASE ==================                                    #dữ liệu nền app
engine = create_engine(
    "sqlite:///family.db",
    connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Tx(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, nullable=False)
    amount = Column(Integer, nullable=False)
    category = Column(String, nullable=False)
    note = Column(String, default="")
    member = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

class Rule(Base):
    __tablename__ = "rules"
    id = Column(Integer, primary_key=True, index=True)
    token = Column(String, nullable=False)          # để mỗi gia đình có rules riêng
    keyword = Column(String, nullable=False)        # vd: "lì xì", "thưởng"
    tx_type = Column(String, nullable=False)        # "income" | "expense"
    category = Column(String, default="Khác")

class Pending(Base):
    __tablename__ = "pending"
    id = Column(Integer, primary_key=True, index=True)
    token = Column(String, nullable=False)
    text = Column(String, nullable=False)
    amount = Column(Integer, nullable=False)
    category = Column(String, default="Khác")
    member = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# ================== SCHEMAS ==================                                     #reset sever
class ResetIn(BaseModel):
    token: str


# ================== TOKEN CHECK ==================                                 #check token
def check_token(token: str):
    if token != APP_TOKEN:
        raise HTTPException(status_code=401, detail="Sai mã gia đình (token)")


# ================== PARSE TIỀN ==================                                  #format tiền (hiện tại chỉ có vnd)
import re

def parse_vnd_amount(text: str):
    t = (text or "").lower().strip()
    t = t.replace(",", ".")
    t = t.replace("vnđ", "").replace("vnd", "").replace("đ", "").strip()

    # BẮT SỐ + ĐƠN VỊ (ưu tiên cái cuối cùng trong câu)
    m = re.findall(r"(\d+(?:\.\d+)?)\s*(tỷ|tỉ|ty|ti|triệu|tr|nghìn|ngàn|k)", t)
    if m:
        num_str, unit = m[-1]
        num = float(num_str)

        if unit in ["tỷ", "tỉ", "ty", "ti"]:
            return int(num * 1_000_000_000)
        if unit in ["triệu", "tr"]:
            return int(num * 1_000_000)
        if unit in ["nghìn", "ngàn", "k"]:
            return int(num * 1_000)

    # Nếu không có đơn vị: lấy số cuối cùng >= 1000 làm VND
    m2 = re.findall(r"(\d+)", t)
    if m2:
        val = int(m2[-1])
        if val >= 1000:
            return val

    return None

# ================== CHAT UI ==================                                     
CHAT_HTML = r"""
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Family Expense Chat</title>  
  <style>
    :root{
      --bg:#0b0f17;
      --panel:#0f1522;
      --card:#121a2a;
      --muted:#93a4c7;
      --text:#e7eeff;
      --line:rgba(255,255,255,.08);
      --me:#2a6aff;
      --bot:#1c2538;
      --danger:#ff4d4d;
      --ok:#21c55d;
      --shadow: 0 12px 30px rgba(0,0,0,.35);
      --radius: 18px;
    }

    *{box-sizing:border-box}
    body{
      margin:0;
      background: radial-gradient(1200px 700px at 30% -10%, rgba(42,106,255,.25), transparent 60%),
                  radial-gradient(900px 500px at 90% 0%, rgba(33,197,93,.18), transparent 55%),
                  var(--bg);
      color:var(--text);
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial;
    }

    .wrap{
      max-width: 980px;
      margin: 24px auto;
      padding: 0 14px;
      display:grid;
      grid-template-columns: 320px 1fr;
      gap: 14px;
    }

    @media (max-width: 900px){
      .wrap{grid-template-columns:1fr}
    }

    .side, .chat{
      background: rgba(18,26,42,.55);
      border:1px solid var(--line);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      backdrop-filter: blur(10px);
      overflow:hidden;
    }

    .side header, .chat header{
      padding: 14px 16px;
      border-bottom: 1px solid var(--line);
      display:flex;
      align-items:center;
      justify-content:space-between;
      gap: 10px;
      background: rgba(15,21,34,.55);
    }

    .brand{
      display:flex; align-items:center; gap:10px;
      font-weight: 700;
      letter-spacing:.2px;
    }
    .dot{
      width:10px;height:10px;border-radius:50%;
      background: linear-gradient(135deg, var(--me), #8b5cf6);
      box-shadow: 0 0 0 6px rgba(42,106,255,.12);
    }
    .subtitle{color:var(--muted); font-size: 12.5px}

    .side .body{
      padding: 14px 16px;
      display:flex;
      flex-direction:column;
      gap: 12px;
    }

    label{font-size:12.5px;color:var(--muted)}
    .field{
      display:flex;
      gap: 8px;
      align-items:center;
      background: rgba(18,26,42,.7);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 10px 12px;
    }
    .field input{
      width:100%;
      border:none;
      outline:none;
      background:transparent;
      color:var(--text);
      font-size: 14.5px;
    }

    .btnrow{display:flex; gap:10px; flex-wrap:wrap}
    button{
      border:1px solid var(--line);
      background: rgba(18,26,42,.8);
      color:var(--text);
      padding: 10px 12px;
      border-radius: 14px;
      cursor:pointer;
      font-weight: 600;
      transition: .15s ease;
      user-select:none;
    }
    button:hover{transform: translateY(-1px); background: rgba(18,26,42,.95)}
    button.primary{
      border-color: rgba(42,106,255,.35);
      background: rgba(42,106,255,.18);
    }
    button.danger{
      border-color: rgba(255,77,77,.35);
      background: rgba(255,77,77,.12);
    }

    .hint{
      font-size: 12.5px;
      color: var(--muted);
      line-height: 1.4;
      border-top: 1px dashed var(--line);
      padding-top: 12px;
      margin-top: 4px;
    }
    .pill{
      display:inline-block;
      padding: 3px 8px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: rgba(255,255,255,.04);
      margin: 3px 4px 0 0;
      font-size: 12px;
      color: var(--muted);
    }

    /* Chat area */
    .chat header .right{
      display:flex; gap:8px; align-items:center;
      color: var(--muted);
      font-size: 12.5px;
    }
    .status{
      display:flex; align-items:center; gap:8px;
    }
    .status .lamp{
      width:8px;height:8px;border-radius:999px;background:var(--ok);
      box-shadow: 0 0 0 5px rgba(33,197,93,.12);
    }

    .messages{
      height: calc(100vh - 190px);
      min-height: 520px;
      max-height: 740px;
      overflow:auto;
      padding: 16px;
      display:flex;
      flex-direction:column;
      gap: 10px;
      scroll-behavior:smooth;
    }
    @media (max-width: 900px){
      .messages{height: 62vh; min-height: 420px}
    }

    /* ===== Message layout gọn ===== */
    .msg{
      display:flex;
      flex-direction:column;
      gap:4px;
      max-width:100%;
    }
    .msg.me{ align-items:flex-end; }
    .msg.bot{ align-items:flex-start; }

    .bubble{
      display:inline-block;
      width: fit-content;
      max-width:78%;
      padding: 10px 12px;
      border-radius: 16px;
      border:1px solid var(--line);
      line-height: 1.35;
      white-space: pre-wrap;
      word-wrap: break-word;
      font-size: 14.5px;
    }
    .msg.me .bubble{
      background: rgba(42,106,255,.22);
      border-color: rgba(42,106,255,.35);
      border-bottom-right-radius: 6px;
    }
    .msg.bot .bubble{
      background: rgba(28,37,56,.75);
      border-bottom-left-radius: 6px;
    }
    .meta{
      font-size: 11.5px;
      color: var(--muted);
      opacity:.75;
    }

    /* ===== Card inside bubble (FIX cái bị cao/dọc) ===== */
    .card{
      min-width: 360px;
      max-width: 560px;
    }
    @media (max-width: 900px){
      .card{min-width: unset; max-width: unset;}
    }

    .title{
      font-weight: 800;
      margin: 0 0 10px 0;
      letter-spacing: .2px;
    }
    .muted{color: var(--muted);}
    .small{font-size: 12.5px;}

    .grid3{
      display:grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-top: 8px;
    }
    .kpi{
      background: rgba(255,255,255,.04);
      border: 1px solid var(--line);
      padding: 10px 12px;
      border-radius: 14px;
    }
    .big{
      font-size: 16px;
      font-weight: 900;
      margin-top: 6px;
      letter-spacing: .2px;
    }

    .row2{
      display:flex;
      align-items:center;
      justify-content:space-between;
      padding: 8px 0;
      border-top: 1px dashed var(--line);
    }
    .row2:first-of-type{ border-top: none; }

    /* Tx list */
    .tx{
      display:grid;
      grid-template-columns: 82px 1fr auto;
      gap: 10px;
      align-items:center;
      padding: 10px 0;
      border-top: 1px solid var(--line);
    }
    .tx:first-of-type{ border-top:none; }
    .txDate{
      color: var(--muted);
      font-size: 12px;
    }
    .txTitle{display:flex; gap:8px; align-items:baseline; flex-wrap:wrap;}
    .txAmt{
      font-weight: 900;
      white-space: nowrap;
    }

    .composer{
      border-top: 1px solid var(--line);
      padding: 12px;
      display:flex;
      gap: 10px;
      background: rgba(15,21,34,.55);
    }
    .composer textarea{
      flex:1;
      resize:none;
      height: 44px;
      max-height: 140px;
      padding: 10px 12px;
      border-radius: 14px;
      border: 1px solid var(--line);
      outline:none;
      background: rgba(18,26,42,.7);
      color: var(--text);
      font-size: 14.5px;
      line-height: 1.35;
    }
    .composer .send{
      width: 110px;
    }

    .toast{
      position: fixed;
      right: 16px;
      bottom: 16px;
      background: rgba(18,26,42,.92);
      border: 1px solid var(--line);
      color: var(--text);
      padding: 10px 12px;
      border-radius: 14px;
      box-shadow: var(--shadow);
      opacity: 0;
      transform: translateY(8px);
      transition: .2s ease;
      pointer-events:none;
      max-width: 360px;
      font-size: 13.5px;
      white-space: pre-wrap;
    }
    .toast.show{
      opacity: 1;
      transform: translateY(0);
    }
  </style>
</head>
<body>
  <div class="wrap">
    <section class="side">
      <header>
        <div>
          <div class="brand"><span class="dot"></span> Family Expense</div>
          <div class="subtitle">Chat UI nội bộ (local)</div>
        </div>
      </header>

      <div class="body">
        <div>
          <label>Mã gia đình (token)</label>
          <div class="field">
            <input id="token" value="FAMILY123" />
          </div>
        </div>

        <div class="btnrow">
          <button class="primary" onclick="getSummary()">📊 Xem báo cáo</button>
          <button onclick="showThisMonth()">🗓️ Tháng này</button>
          <button class="danger" onclick="doReset()">🧹 Reset</button>
          <button class="danger" onclick="doResetRules()">🧠 Reset trí nhớ</button>
        </div>

        <div class="hint">
          Gõ kiểu tự nhiên:
          <div>
            <span class="pill">mẹ đi chợ 120k</span>
            <span class="pill">xăng 50k</span>
            <span class="pill">lương tháng này 20 triệu</span>
            <span class="pill">điện 350k</span>
          </div>
          <div style="margin-top:8px">Enter để gửi • Shift+Enter xuống dòng</div>
        </div>
      </div>
    </section>

    <section class="chat">
      <header>
        <div class="brand"><span class="dot"></span> Chat</div>
        <div class="right">
          <div class="status"><span class="lamp"></span><span id="st">Ready</span></div>
        </div>
      </header>

      <div id="messages" class="messages"></div>

      <div class="composer">
        <textarea id="msg" placeholder="Nhập giao dịch… (vd: mẹ đi chợ 120k)"></textarea>
        <button class="primary send" onclick="send()">Gửi</button>
      </div>
    </section>
  </div>

  <div id="toast" class="toast"></div>

<script>   
async function doResetRules(){
  const token = $("token").value.trim();
  setStatus("Loading…");
  try{
    const res = await fetch("/reset_rules", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({ token })
    });
    const data = await safeJson(res);
    if(!res.ok){
      addBubble("bot", "❌ " + (data.detail || JSON.stringify(data)), nowTime());
    }else{
      addBubble("bot", `🧠 Đã xoá ${data.deleted ?? 0} rule (trí nhớ)`, nowTime());
    }
  }catch(e){
    addBubble("bot", "❌ Không gọi được /reset_rules", nowTime());
  }finally{
    setStatus("Ready");
  }
}                           
async function confirmTx(pendingId, txType, remember=true){
  const token = $("token").value.trim();
  setStatus("Saving…");
  try{
    const res = await fetch("/ai/confirm", {
      method:"POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        token,
        pending_id: pendingId,
        tx_type: txType,
        remember: remember
      })
    });
    const data = await safeJson(res);
    if(!res.ok){
      addBubble("bot", "❌ " + (data.detail || JSON.stringify(data)), nowTime());
    }else{
      addBubble("bot", data.message || "✅ OK", nowTime());
    }
  }catch(e){
    addBubble("bot", "❌ Không gọi được /ai/confirm", nowTime());
  }finally{
    setStatus("Ready");
  }
}

const $ = (id) => document.getElementById(id);

function nowTime(){
  const d = new Date();
  return d.toLocaleTimeString("vi-VN", {hour:"2-digit", minute:"2-digit"});
}

function setStatus(t){
  const el = $("st");
  if(el) el.textContent = t;
}

async function safeJson(res){
  try{ return await res.json(); } catch(e){ return {}; }
}

function fmtVND(n){
  try{
    return new Intl.NumberFormat("vi-VN").format(Number(n||0)) + " VND";
  }catch(e){
    return (n||0) + " VND";
  }
}

function escapeHtml(s){
  return String(s ?? "")
    .replaceAll("&","&amp;")
    .replaceAll("<","&lt;")
    .replaceAll(">","&gt;")
    .replaceAll('"',"&quot;")
    .replaceAll("'","&#039;");
}

function addBubble(role, text, meta=""){
  addCard(role, `<div>${escapeHtml(text)}</div>`, meta);
}

function addCard(role, html, meta=""){
  const messages = $("messages");
  const wrap = document.createElement("div");
  wrap.className = "msg " + (role === "me" ? "me" : "bot");

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = html;

  const metaEl = document.createElement("div");
  metaEl.className = "meta";
  metaEl.textContent = meta || nowTime();

  wrap.appendChild(bubble);
  wrap.appendChild(metaEl);

  messages.appendChild(wrap);
  messages.scrollTop = messages.scrollHeight;
}

function renderSummaryCard(data){
  const income = data.income || 0;
  const expense = data.expense || 0;
  const saving = data.saving || 0;

  const cats = Object.entries(data.by_category || {})
    .sort((a,b)=> (b[1]||0) - (a[1]||0))
    .slice(0,5);

  const catRows = cats.length
    ? cats.map(([k,v])=>`
        <div class="row2">
          <span class="muted">${escapeHtml(k)}</span>
          <b>${fmtVND(v)}</b>
        </div>
      `).join("")
    : `<div class="muted small">Chưa có danh mục.</div>`;

  return `
    <div class="card">
      <div class="title">📊 Báo cáo</div>

      <div class="grid3">
        <div class="kpi">
          <div class="muted small">Thu</div>
          <div class="big">${fmtVND(income)}</div>
        </div>
        <div class="kpi">
          <div class="muted small">Chi</div>
          <div class="big">${fmtVND(expense)}</div>
        </div>
        <div class="kpi">
          <div class="muted small">Tiết kiệm</div>
          <div class="big">${fmtVND(saving)}</div>
        </div>
      </div>

      <div class="muted small" style="margin-top:10px">Tổng giao dịch: <b>${data.count ?? 0}</b></div>

      <div class="title" style="margin-top:12px">Top danh mục</div>
      ${catRows}
    </div>
  `;
}

function renderTxListCard(items, title){
  const arr = Array.isArray(items) ? items : [];
  let income = 0, expense = 0;

  const rows = arr.slice(0,30).map(tx=>{
    const t = tx.type;
    const amt = Number(tx.amount||0);
    if(t === "income") income += amt; else expense += amt;

    const date = (tx.created_at || "").toString().slice(0,10);
    const sign = t === "income" ? "+" : "-";

    return `
      <div class="tx">
        <div class="txDate">${escapeHtml(date)}</div>
        <div class="txMain">
          <div class="txTitle">
            <b>${escapeHtml(tx.category || "Khác")}</b>
            <span class="muted small">• ${escapeHtml(tx.member || "—")}</span>
          </div>
          <div class="muted small">${escapeHtml(t)}</div>
        </div>
        <div class="txAmt">${sign}${fmtVND(amt)}</div>
      </div>
    `;
  }).join("");

  return `
    <div class="card">
      <div class="title">${escapeHtml(title)}</div>

      <div class="grid3" style="margin-bottom:10px">
        <div class="kpi"><div class="muted small">Thu</div><div class="big">${fmtVND(income)}</div></div>
        <div class="kpi"><div class="muted small">Chi</div><div class="big">${fmtVND(expense)}</div></div>
        <div class="kpi"><div class="muted small">Chênh</div><div class="big">${fmtVND(income-expense)}</div></div>
      </div>

      <div class="muted small">Hiển thị: ${Math.min(arr.length,30)}/${arr.length}</div>
      <div style="margin-top:8px">${arr.length ? rows : `<div class="muted small">Chưa có giao dịch.</div>`}</div>
    </div>
  `;
}

async function send(){
  const text = $("msg").value.trim();
  const token = $("token").value.trim();
  if(!text) return;

  addBubble("me", text, nowTime());
  $("msg").value = "";

  setStatus("Loading…");
  try{
    const res = await fetch("/ai/add", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ text, token })
    });

    const data = await safeJson(res);

    if(!res.ok){
      addBubble("bot", "❌ " + (data.detail || JSON.stringify(data)), nowTime());
    } else {
      if(data.need_confirm){
        const pid = data.pending_id;
        const html = `
          <div><b>🤔 ${escapeHtml(data.question || "Thu hay Chi?")}</b></div>
          <div class="muted" style="margin-top:6px">
            ${escapeHtml(data.text)} • <b>${fmtVND(data.amount)}</b>
          </div>
          <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">
            <button class="primary" onclick="confirmTx(${pid}, 'income')">✅ Thu</button>
            <button onclick="confirmTx(${pid}, 'expense')">💸 Chi</button>
            <button onclick="confirmTx(${pid}, 'income', false)">Thu (không nhớ)</button>
            <button onclick="confirmTx(${pid}, 'expense', false)">Chi (không nhớ)</button>
          </div>
        `;
        addCard("bot", html, nowTime());
      } else {
        addBubble("bot", data.message || "✅ OK", nowTime());
      }
    }

  } catch(e){
    addBubble("bot", "❌ Không gọi được /ai/add", nowTime());
  } finally {
    setStatus("Ready");
  }
}

async function getSummary(){
  const token = $("token").value.trim();
  setStatus("Loading…");
  try{
    const res = await fetch("/summary?token=" + encodeURIComponent(token));
    const data = await safeJson(res);
    if(!res.ok){
      addBubble("bot", "❌ " + (data.detail || JSON.stringify(data)), nowTime());
    }else{
      addCard("bot", renderSummaryCard(data), nowTime());
    }
  }catch(e){
    addBubble("bot", "❌ Không gọi được /summary", nowTime());
  }finally{
    setStatus("Ready");
  }
}

async function showThisMonth(){
  const token = $("token").value.trim();
  const d = new Date();
  const month = d.getMonth() + 1;
  const year = d.getFullYear();

  setStatus("Loading…");
  try{
    const res = await fetch(`/transactions?token=${encodeURIComponent(token)}&month=${month}&year=${year}`);
    const data = await safeJson(res);
    if(!res.ok){
      addBubble("bot", "❌ " + (data.detail || JSON.stringify(data)), nowTime());
    }else{
      addCard("bot", renderTxListCard(data, `🗓️ Giao dịch tháng ${month}/${year}`), nowTime());
    }
  }catch(e){
    addBubble("bot", "❌ Không gọi được /transactions", nowTime());
  }finally{
    setStatus("Ready");
  }
}

async function doReset(){
  const token = $("token").value.trim();
  setStatus("Loading…");
  try{
    const res = await fetch("/reset", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({ token })
    });
    const data = await safeJson(res);
    if(!res.ok){
      addBubble("bot", "❌ " + (data.detail || JSON.stringify(data)), nowTime());
    }else{
      addBubble("bot", `🧹 Đã reset (${data.deleted ?? 0} giao dịch)`, nowTime());
    }
  }catch(e){
    addBubble("bot", "❌ Không gọi được /reset", nowTime());
  }finally{
    setStatus("Ready");
  }
}

// Enter để gửi, Shift+Enter xuống dòng
document.addEventListener("keydown", (e)=>{
  if(e.key==="Enter" && !e.shiftKey){
    const el = document.activeElement;
    if(el && el.id==="msg"){
      e.preventDefault();
      send();
    }
  }
});
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)                                              #chay chat
def home():
    return CHAT_HTML  


# ================== AI ADD ==================
def find_rule(db, token: str, text_low: str):
    rules = db.query(Rule).filter(Rule.token == token).all()
    rules = sorted(rules, key=lambda r: len(r.keyword), reverse=True)
    for r in rules:
        if r.keyword.lower() in text_low:
            return r
    return None
@app.post("/ai/add")
def ai_add(payload: dict = Body(...)):
    text = (payload.get("text") or "").strip()
    token = (payload.get("token") or "").strip()
    remember_default = bool(payload.get("remember_default", True))  # optional

    check_token(token)
    if not text:
        raise HTTPException(status_code=400, detail="Thiếu text")

    text_low = text.lower()

    # số tiền
    amount = parse_vnd_amount(text_low)
    if amount is None:
        raise HTTPException(status_code=400, detail="Không hiểu số tiền")

    # danh mục (như bạn đang làm)
    if "chợ" in text_low:
        category = "Ăn uống"
    elif "xăng" in text_low:
        category = "Đi lại"
    elif "điện" in text_low or "nước" in text_low:
        category = "Sinh hoạt"
    else:
        category = "Khác"

    # member (như bạn đang làm)
    member = ""
    for name in ["mẹ","ba","bố","cha","anh","chị","em"]:
        if name in text_low:
            member = name.capitalize()
            break

    db = SessionLocal()

    # 1) Ưu tiên rule đã học
    rule = find_rule(db, token, text_low)
    if rule:
        tx_type = rule.tx_type
        if rule.category and rule.category != "Khác":
            category = rule.category
    else:
        # 2) keyword mặc định
        income_words = ["lương", "thu", "nhận", "bán", "hoàn tiền", "refund"]
        expense_words = ["mua", "trả", "đóng", "tiền điện", "tiền nước", "ăn", "uống", "xăng", "đi chợ"]

        hit_income = any(w in text_low for w in income_words)
        hit_expense = any(w in text_low for w in expense_words)

        if hit_income and not hit_expense:
            tx_type = "income"
        elif hit_expense and not hit_income:
            tx_type = "expense"
        else:
            # 3) Không chắc -> tạo pending và hỏi lại
            p = Pending(
                token=token,
                text=text,
                amount=amount,
                category=category,
                member=member
            )
            db.add(p)
            db.commit()
            db.refresh(p)
            db.close()

            return {
                "need_confirm": True,
                "pending_id": p.id,
                "text": text,
                "amount": amount,
                "category": category,
                "question": "Khoản này là THU hay CHI?"
            }

    # Nếu chắc -> lưu luôn
    tx = Tx(
        type=tx_type,
        amount=amount,
        category=category,
        note=text,
        member=member
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    db.close()

    return {
        "need_confirm": False,
        "message": f"✅ Đã thêm {tx_type.upper()} {amount:,} VND | {category}"
    }
class ConfirmIn(BaseModel):
    token: str
    pending_id: int
    tx_type: str              # income | expense
    remember: bool = True     # có lưu rule không
    keyword: str | None = None
    category: str | None = None

@app.post("/ai/confirm")
def ai_confirm(req: ConfirmIn):
    check_token(req.token)
    if req.tx_type not in ("income", "expense"):
        raise HTTPException(400, detail="tx_type phải là income hoặc expense")

    db = SessionLocal()
    p = db.query(Pending).filter(Pending.id == req.pending_id, Pending.token == req.token).first()
    if not p:
        db.close()
        raise HTTPException(404, detail="Pending không tồn tại hoặc đã xử lý")

    # lưu transaction
    tx = Tx(
        type=req.tx_type,
        amount=p.amount,
        category=(req.category or p.category or "Khác"),
        note=p.text,
        member=p.member or ""
    )
    db.add(tx)

    # học rule nếu user muốn
    if req.remember:
        kw = (req.keyword or "").strip().lower()

        # auto keyword: lấy cụm sau chữ "tiền " nếu có, hoặc lấy 2 từ đầu
        if not kw:
            if "tiền " in p.text.lower():
                kw = p.text.lower().split("tiền ", 1)[1].strip().split()[0:2]
                kw = " ".join(kw).strip()
            else:
                kw = " ".join(p.text.lower().strip().split()[:2])

        if kw:
            existed = db.query(Rule).filter(Rule.token==req.token, Rule.keyword==kw).first()
            if existed:
                existed.tx_type = req.tx_type
                existed.category = (req.category or existed.category or "Khác")
            else:
                db.add(Rule(
                    token=req.token,
                    keyword=kw,
                    tx_type=req.tx_type,
                    category=(req.category or p.category or "Khác")
                ))

    # xoá pending
    db.delete(p)

    db.commit()
    db.close()

    return {
        "message": f"✅ OK. Đã lưu {req.tx_type.upper()} {tx.amount:,} VND | {tx.category}"
    }

# ================== SUMMARY ==================
@app.get("/summary")
def summary(token: str):
    check_token(token)

    db = SessionLocal()
    rows = db.query(Tx).all()

    income = sum(t.amount for t in rows if t.type=="income")
    expense = sum(t.amount for t in rows if t.type=="expense")
    saving = income - expense

    by_category={}
    for t in rows:
        by_category[t.category]=by_category.get(t.category,0)+t.amount

    db.close()

    return {
        "income": income,
        "expense": expense,
        "saving": saving,
        "by_category": by_category,
        "count": len(rows)
    }


# ================== LIST + MONTH FILTER ==================
@app.get("/transactions")
def get_transactions(
    token: str,
    month: int = Query(None, ge=1, le=12),
    year: int = Query(None)
):
    check_token(token)

    db = SessionLocal()
    query = db.query(Tx)

    if month:
        query = query.filter(extract("month", Tx.created_at) == month)
    if year:
        query = query.filter(extract("year", Tx.created_at) == year)

    results = query.order_by(Tx.created_at.desc()).all()
    db.close()

    return [
        {
            "id": tx.id,
            "type": tx.type,
            "amount": tx.amount,
            "category": tx.category,
            "member": tx.member,
            "created_at": str(tx.created_at),
        }
        for tx in results
    ]


# ================== RESET ==================
@app.post("/reset_rules")
def reset_rules(req: ResetIn):
    check_token(req.token)
    db = SessionLocal()
    deleted = db.query(Rule).filter(Rule.token == req.token).delete()
    db.commit()
    db.close()
    return {"deleted": deleted}

@app.post("/reset")
def reset_all(req: ResetIn):
    check_token(req.token)

    db = SessionLocal()
    deleted = db.query(Tx).delete()
    db.commit()
    db.close()

    return {"deleted": deleted}
