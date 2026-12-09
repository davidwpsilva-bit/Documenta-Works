"""Self-contained local setup, with no remote assets or analytics."""

PAGE = r"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%201932%201932%22%3E%3Cg%20transform%3D%22translate%28966%20966%29%20scale%28.82%29%20translate%28-965%20-965%29%22%3E%3Crect%20x%3D%2290%22%20y%3D%22445%22%20width%3D%22338%22%20height%3D%22337%22%20rx%3D%2238%22%20fill%3D%22%236A38E8%22%2F%3E%3Cpath%20fill%3D%22%235BBBEC%22%20d%3D%22M1077%20163A38%2038%200%200%201%201135%20130L1678%20421C1780%20476%201840%20580%201840%20693V1110C1840%201040%201795%20975%201732%20941L1118%20614C1095%20601%201077%20575%201077%20547Z%22%2F%3E%3Cpath%20fill%3D%22%236A38E8%22%20d%3D%22M689%20913H1039A38%2038%200%200%201%201077%20951V1273C1077%201305%201112%201325%201135%201307L1728%20990C1745%20981%201748%20957%201732%20941C1795%20975%201840%201040%201840%201110V1240C1840%201352%201778%201457%201678%201510L1135%201800C1112%201812%201077%201795%201077%201768V1376C1077%201355%201060%201338%201039%201338H689A38%2038%200%200%201%20651%201300V951A38%2038%200%200%201%20689%20913Z%22%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"><title>Documenta Works</title><style nonce="__SESSION__">
/* ==== Tokens ==== */
:root{font-family:'Segoe UI',system-ui,sans-serif;color:#fff;background:#1b053e;color-scheme:dark;
--accent:#e6d2ff;--accent-hover:#f3e9ff;--accent-ink:#260d44;--accent-edge:#e3c4ffb3;
--muted:#efe4fb;--line:#ffffff28;--glass-border:#ffffff35;--focus:#f4db99;--error:#ffd2c5;
--ok:#bbefce;--warn:#ffcf8a;--rail-w:264px;--side:var(--rail-w);--status-h:48px;--solid-step:#533775;--solid-step-hover:#613f86;--solid-step-active:#6b4693;--solid-panel:#2e1848;--solid-raised:#3a2358;--solid-raised-hover:#47296b;--solid-selected:#4b2d70;--solid-side:#25103f}
html{scroll-padding-bottom:200px;scrollbar-gutter:stable}

/* ==== Base ==== */
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 12% 8%,#b6c6ef65,transparent 34%),radial-gradient(ellipse at 76% 28%,#af7de34d,transparent 32%),radial-gradient(ellipse at 95% 78%,#ecd6a64d,transparent 28%),linear-gradient(135deg,#221040,#180731 65%,#301249);background-attachment:fixed}
button,input,select{font:inherit}
button,a,input,select,summary{outline-offset:5px}
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible,textarea:focus-visible{outline:3px solid var(--focus)}
textarea:focus-visible{outline-offset:4px}
a{color:var(--accent);text-underline-offset:4px}
h1{font-size:clamp(25px,3vw,36px);font-weight:500;letter-spacing:-.03em;margin:0 0 8px}
p{line-height:1.6;margin:8px 0;color:var(--muted)}
fieldset{border:0;padding:0;margin:0}
::selection{background:var(--accent);color:var(--accent-ink)}

/* ==== Buttons ==== */
button{cursor:pointer;min-height:44px;border:0;border-radius:12px;padding:12px 20px;background:var(--accent);color:var(--accent-ink);font-weight:600;transition:background .16s}
button:hover{background:var(--accent-hover)}
button:disabled{opacity:.45;cursor:not-allowed}
button:not(.step){box-shadow:inset 0 1px 0 #ffffff8c,0 5px 14px -7px #08001480}
.secondary{background:linear-gradient(140deg,#ffffff13,#ffffff04);color:#fff;border:1px solid var(--glass-border);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px)}
.secondary:hover{background:linear-gradient(140deg,#ffffff24,#ffffff0b)}
#google-login{display:inline-flex;align-items:center;min-height:44px;padding:12px 18px;border-radius:10px;background:var(--accent);color:var(--accent-ink);font-weight:600}

/* ==== App shell: sidebar + main ==== */
.app{display:grid;grid-template-columns:var(--side) minmax(0,1fr);min-height:100dvh}
.sidebar{position:sticky;top:0;height:100dvh;display:flex;flex-direction:column;gap:24px;padding:24px;overflow-y:auto;border-right:1px solid var(--glass-border);background:linear-gradient(180deg,#d4b0fb24,#ffffff08 55%,#b99be914);backdrop-filter:blur(26px) saturate(145%);-webkit-backdrop-filter:blur(26px) saturate(145%);box-shadow:inset -1px 0 0 #ffffff14,inset 0 1px 0 #ffffff40,18px 0 45px -30px #080014b3}
.brand{grid-area:brand;display:flex;gap:12px;align-items:center;padding:0;font-size:17px;font-weight:700;letter-spacing:-.02em;white-space:nowrap}
.brand-mark{display:grid;place-items:center;flex:none;width:36px;height:36px}.brand-mark svg{width:100%;height:100%;filter:drop-shadow(0 0 1px rgba(255,255,255,.55)) drop-shadow(0 2px 6px rgba(106,56,232,.45))}
.side-conn{display:flex;flex-direction:column;gap:8px}
.conn-section{display:none;margin-top:32px;padding-top:16px;border-top:1px solid var(--line)}
.conn-section h2{margin:0 0 8px;font-size:14px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.side-foot{grid-area:foot;margin-top:auto;display:flex;flex-direction:column;align-items:stretch;gap:8px;font-size:14px;color:var(--muted)}
#presence-button,#connection{display:flex;align-items:center;gap:10px;justify-content:flex-start;text-align:left;font-size:14px;font-weight:500;padding:8px 10px;min-height:44px;border:0;border-left:2px solid transparent;border-radius:10px;background:none;box-shadow:none;backdrop-filter:none;-webkit-backdrop-filter:none;color:var(--muted)}
#presence-button:hover{background:#ffffff12;color:#fff}
#presence-button:before,#connection:before{content:"";flex:none;width:8px;height:8px;border-radius:50%;background:#bdaacd}
#presence-button[data-proof=ok]:before,#connection[data-state=ok]:before{background:var(--ok)}
#presence-button[data-proof=failed]:before{background:var(--warn)}
#runtime-version{padding:0 10px;font-size:12px;opacity:.8}
.main{min-width:0;padding:56px 48px 48px}
.main-inner{max-width:880px;margin:0 auto}
footer{margin-top:40px;padding-top:20px;border-top:1px solid var(--line);font-size:14px;color:var(--muted)}

/* Navegação principal (igual em chat e setup) */
.app-nav{display:flex;flex-direction:column;gap:6px;margin:0}
.app-nav .nav-item{position:relative;display:flex;align-items:center;gap:12px;min-height:48px;padding:10px 14px;border:1px solid transparent;border-radius:14px;color:#fff;font-size:15px;font-weight:500;line-height:1.2;text-decoration:none;transition:background .16s,border-color .16s}
.app-nav .nav-item:hover{background:#ffffff14}
.app-nav svg{width:20px;height:20px;flex:none;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.app-nav .nav-label{flex:0 0 auto}
.app-nav .nav-item[aria-current=page]{background:linear-gradient(125deg,#dabaff4d,#b99be926);border-color:#ffffff55;box-shadow:inset 0 1px 0 #ffffff60;font-weight:600}
.app-nav .nav-item[aria-current=page]:before{content:"";position:absolute;left:5px;top:12px;bottom:12px;width:4px;border-radius:4px;background:var(--accent)}
.nav-badge{flex:none;width:10px;height:10px;margin-left:auto;padding:0;border:0;border-radius:50%;background:var(--warn);font-size:0;line-height:0;overflow:hidden}
.nav-badge:empty{display:none}
.nav-dot{display:none;flex:none;width:9px;height:9px;border-radius:50%;background:#bbefce;box-shadow:0 0 0 3px #bbefce33}
.app-nav .nav-item[data-ready=true] .nav-dot{display:block}
.app-nav .nav-item[data-ready=true] .nav-badge{display:none}
.side-sep{height:1px;margin:-6px 0;border:0;background:#ffffff28}
.button-primary{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:14px 26px;border-radius:14px;background:#e6d2ff;color:#260d44;font-size:16px;font-weight:700;text-decoration:none;box-shadow:inset 0 1px 0 #ffffff8c,0 8px 20px -10px #080014b3;transition:background .16s}
.button-primary:hover{background:#f3e9ff}

/* ==== Liquid glass surfaces ==== */
.saved,.banner{border:1px solid var(--glass-border);backdrop-filter:blur(24px) saturate(145%);-webkit-backdrop-filter:blur(24px) saturate(145%);box-shadow:inset 0 1px 0 #ffffff70,inset 1px 0 0 #ffffff20,inset 0 -1px 0 #ffffff0c,0 18px 45px -24px #080014b3}

/* ==== Steps (vertical rail) ==== */
.steps{display:flex;flex-direction:column}
.step{position:relative;display:grid;grid-template-columns:44px minmax(0,1fr);gap:14px;align-items:start;width:100%;min-height:76px;padding:14px 12px;border:1px solid transparent;border-radius:16px;text-align:left;color:#fff;font-weight:400;background:transparent;transition:background .2s,border-color .2s}
.step:hover{background:#ffffff12}
.step[aria-selected=true]{background:linear-gradient(125deg,#d4b0fb3a,#aa81da1c);border-color:#ffffff4d;box-shadow:inset 0 1px 0 #ffffff60}
.step:not(:last-child)::after{content:"";position:absolute;left:33px;top:62px;bottom:-12px;width:2px;border-radius:2px;background:#ffffff26}
.step[data-state=done]::after{background:linear-gradient(var(--ok),var(--accent))}
.num{display:grid;place-items:center;width:44px;height:44px;border-radius:50%;border:1px solid #ffffff45;background:#ffffff12;font-size:15px;font-weight:600;font-variant-numeric:tabular-nums;color:#fff}
.step[aria-selected=true] .num{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.step[data-state=done] .num{font-size:0;background:#bbefce30;border-color:#bbefce99;color:var(--ok)}
.step[data-state=done] .num:after{content:"\2713";font-size:20px;font-weight:600}
.step-body{display:flex;flex-direction:column;align-items:flex-start;min-width:0;padding-top:2px}
.step-body strong{font-size:16px;font-weight:500;line-height:1.3}
.step-body .sub{font-size:14px;line-height:1.4;color:var(--muted);margin-top:2px}
.step .state{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:500;line-height:1.2;color:#f3eaff;margin-top:8px;padding:4px 10px;border:1px solid #ffffff30;border-radius:999px;background:#ffffff14}
.step[data-state=progress] .state{color:#fff;border-color:#d6b8ff80;background:#b98cf040}
.step[data-state=progress] .state:before{content:"";flex:none;width:10px;height:10px;border:2px solid #ffffff40;border-top-color:#fff;border-radius:50%;animation:loading-turn 1s linear infinite}
.step[data-state=done] .state{color:var(--ok);border-color:#bbefce66;background:#bbefce1f}
.step[data-state=attention] .state{color:var(--warn);border-color:#ffcf8a66;background:#ffcf8a1f}

/* ==== Banners ==== */
.saved,.banner{margin:0 0 24px;padding:20px 24px;border-radius:18px;background:linear-gradient(125deg,#c3a0ef1f,#ffffff08)}
.saved h2,.banner h2{font-size:18px;font-weight:500;margin:0}
.saved p,.banner p{font-size:14px}
.split{display:flex;justify-content:space-between;align-items:center;gap:14px}
.metrics{display:flex;gap:28px;flex-wrap:wrap;font-size:14px}
.metrics b{font-variant-numeric:tabular-nums}
.command{display:block;font-size:14px;padding:16px;border:1px solid #ffffff18;border-radius:10px;background:#16092e85;color:#f0e3ff;overflow-wrap:anywhere}
#command{white-space:pre-wrap}

/* ==== Panels (flat, sections split by thin lines) ==== */
.panel[role=tabpanel]{padding:0}
.eyebrow{margin:0 0 12px;font-size:14px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.panel h2{font-size:clamp(30px,3.4vw,42px);font-weight:500;letter-spacing:-.03em;line-height:1.12;margin:0 0 10px}
.panel-head{padding-bottom:32px}
.panel-head>div{max-width:min(100%,44rem)}
.panel-head h2{text-wrap:balance}
.panel-head p,.step-hint{text-wrap:pretty;font-size:15px}
.panel-head .hint{margin:12px 0 0}
.panel>.field,.panel>form,.panel>fieldset,.panel>#specific,.panel>.actions,.panel>#progress{padding:32px 0;border-top:1px solid var(--line);margin:0}
.panel>#progress{margin-top:0;border-radius:0;border-left:0;border-right:0;border-bottom:0;background:none;box-shadow:none}
#specific>.split h3{margin:0;font-size:19px;font-weight:500}
#specific>.fields{margin-top:20px}
#panel1[aria-busy=true]{cursor:progress}

/* ==== Forms ==== */
.fields{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.field label{display:block;font-size:14px;margin-bottom:9px}
input,select,textarea{width:100%;padding:12px;border:1px solid var(--glass-border);border-radius:10px;background:#17082e8c;color:#fff}
input,select{min-height:46px;box-shadow:inset 0 1px 5px #08001433}
textarea{font:inherit;resize:vertical}
.drop-zone{position:relative;display:flex;flex-direction:column;align-items:center;gap:8px;padding:44px 24px;text-align:center;border:2px dashed #ffffff55;border-radius:20px;background:linear-gradient(140deg,#ffffff13,#ffffff04);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);transition:border-color .16s,background .16s}
.drop-zone:hover,.drop-zone[data-drag=true]{border-color:var(--accent);background:linear-gradient(140deg,#d6b8ff2e,#ffffff0a)}
.drop-zone:focus-within{outline:3px solid var(--focus);outline-offset:4px}
.drop-zone:has(input:disabled){opacity:.5}
.drop-zone input{position:absolute;inset:0;width:100%;height:100%;min-height:0;padding:0;opacity:0;cursor:pointer;outline:0;box-shadow:none}
.drop-zone svg{width:48px;height:48px;color:var(--accent);pointer-events:none}
.drop-title{font-size:16px;color:#fff;pointer-events:none}
.drop-file{min-height:1.4em;font-size:14px;font-weight:600;color:var(--ok);overflow-wrap:anywhere;pointer-events:none}
select option{background:#28133e;color:#fff}
input::placeholder{color:#d9c8ec}
input[type=radio]{width:18px;min-height:18px;accent-color:#d5b5f6;box-shadow:none}
.actions{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:24px}
.hint{font-size:14px;color:var(--muted)}
.link-input-label{display:block;line-height:1.6;margin:8px 0 32px}
.scopes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:22px 0 0}
.scope{position:relative;display:flex;flex-direction:column;align-items:flex-start;gap:14px;min-height:150px;padding:22px;border:1px solid var(--line);border-radius:18px;background:#ffffff06;cursor:pointer;transition:background .16s,border-color .16s}
.scope:hover{background:#ffffff0f}
.scope:has(input:checked){border-color:var(--accent-edge);background:#c79bf526}
.scope-icon{width:34px;height:34px;color:#e5ccff;flex:none}
.scope strong{display:block;font-weight:500;font-size:17px}
.scope small{display:block;font-size:14px;line-height:1.5;color:var(--muted);margin-top:5px}
.scope input{position:absolute;top:18px;right:18px;margin:0}
.status{position:static;margin:0 0 24px;display:flex;gap:12px;align-items:center;min-height:var(--status-h);padding:10px 20px;border:1px solid var(--glass-border);border-radius:24px;background:linear-gradient(125deg,#4a2d6ee6,#2a1646e6);backdrop-filter:blur(24px) saturate(145%);-webkit-backdrop-filter:blur(24px) saturate(145%);box-shadow:inset 0 1px 0 #ffffff50,0 18px 45px -18px #080014e6;font-size:14px;color:#efe4fb;overflow-wrap:anywhere}
.dot{width:8px;height:8px;background:#d1bbeb;border-radius:50%;flex:none}
.status[data-error=true]{color:var(--error);border-color:#ffb09c80}
.status[data-error=true] .dot{background:#ffb09c}
.status[data-busy=true] .dot{width:16px;height:16px;border:2px solid #ffffff40;border-top-color:#fff;background:transparent;animation:loading-turn 1s linear infinite}

/* ==== Folder gallery and selection ==== */
#folders{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:20px}
.empty-folders{grid-column:1/-1}
.folder-tile{position:relative;min-width:0;overflow:hidden;border:1px solid #ffffff2b;border-radius:16px;background:linear-gradient(135deg,#dbc2ff16,#ffffff04);box-shadow:inset 0 1px 0 #ffffff28}
.folder-tile[data-selected=true]{border-color:var(--accent-edge);background:linear-gradient(135deg,#d1a5ff32,#b390e414)}
.folder-pick{display:flex;flex-direction:column;align-items:flex-start;width:100%;min-height:150px;padding:20px 20px 18px 20px;border:0;border-radius:0;background:transparent;color:#fff;text-align:left;box-shadow:none!important}
.folder-pick:hover{background:#ffffff09}
.folder-pick svg{width:48px;height:40px;color:#e5ccff;margin-bottom:17px}
.folder-pick strong{font-size:15px;font-weight:500;line-height:1.4;overflow-wrap:anywhere}
.folder-pick small{font-size:14px;font-weight:400;color:var(--muted);margin-top:6px;overflow-wrap:anywhere}
.folder-mark{display:inline-flex;align-items:center;justify-content:center;min-height:36px;margin-top:14px;padding:6px 16px;border:1px solid #ffffff7a;border-radius:999px;background:#ffffff1a;color:#fff;font-size:14px;font-weight:600;line-height:1.2}
.folder-tile[data-selected=true] .folder-mark{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.folder-open{display:block;width:100%;min-height:44px;padding:10px 20px;border:0;border-top:1px solid #ffffff1c;border-radius:0;background:#ffffff04;color:#e7d7fa;font-size:14px;text-align:left;box-shadow:none!important}
.folder-open:hover{background:#ffffff10}
.folder-pick:focus-visible,.folder-open:focus-visible{outline-offset:-4px}
.folder-pick:disabled,.folder-open:disabled{opacity:.5}
.link-tile{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;min-height:194px;padding:20px;border-style:dashed;color:#fff;text-align:left;box-shadow:inset 0 1px 0 #ffffff28!important}
.link-tile:hover{background:#ffffff12}
.link-tile[aria-expanded=true]{border-color:var(--accent-edge);background:#c79bf519}
.link-symbol{font-size:34px;font-weight:300;line-height:1;margin-bottom:20px;color:#e5ccff}
.link-tile strong{font-size:15px;font-weight:500;line-height:1.4}
.link-tile small{font-size:14px;font-weight:400;color:var(--muted);margin-top:7px}
#link-entry{margin-top:18px}
#link-entry>summary{display:none}
#folder-path{margin-top:16px;gap:8px}
#folder-path button{font-size:14px;padding:8px 12px}
#more-folders{margin-top:16px}
#context-notice{margin-top:10px}
#recent-folders{padding-left:18px;line-height:1.8;overflow-wrap:anywhere}
.selection-box{position:static;z-index:3;display:flex;align-items:center;justify-content:space-between;gap:24px;margin-top:8px;padding:16px 20px;border:1px solid var(--glass-border);border-radius:20px;background:linear-gradient(125deg,#3f2561e6,#27113de6);backdrop-filter:blur(24px) saturate(145%);-webkit-backdrop-filter:blur(24px) saturate(145%);box-shadow:inset 0 1px 0 #ffffff50,0 18px 45px -18px #080014e6}
.selection-box.has-selection{position:sticky;bottom:calc(var(--status-h) + 28px)}
.selection-info{flex:1;min-width:0}
.selection-box strong{font-size:14px}
.selection-tags{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.selection-tags:empty{margin-top:0}
.selection-tag{font-size:14px;padding:8px 12px;min-height:36px}
.sync-wrap{flex:none;display:flex;flex-direction:column;align-items:flex-end;gap:6px;max-width:260px}
.sync-wrap .hint{font-size:14px;margin:0;text-align:right;line-height:1.4}
#sync{padding:14px 24px}

/* ==== Progress ==== */
progress{width:100%;height:9px;accent-color:#dab7ff;margin:20px 0}
#progress{margin-top:24px;padding:24px;border:1px solid #ffffff30;border-radius:16px;background:linear-gradient(125deg,#e8d5ff12,#ffffff05)}
.loading-heading{display:flex;align-items:center;gap:12px;margin:0 0 8px;font-size:19px;font-weight:500}
.loading-spinner{flex:none;width:22px;height:22px;border:2px solid #ffffff30;border-top-color:#eedcff;border-radius:50%;animation:loading-turn 1s linear infinite}
@keyframes loading-turn{to{transform:rotate(360deg)}}

/* ==== Diagnostics and integration ==== */
details{border-top:1px solid var(--line);margin:0;padding:16px 0}
.panel>details,.field>details,.main-inner>details{margin-top:24px}
details details{margin-top:16px}
summary{display:flex;align-items:center;gap:10px;cursor:pointer;min-height:44px;font-size:14px;list-style:none}
summary::-webkit-details-marker{display:none}
summary:before{content:"";flex:none;width:7px;height:7px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(-45deg);transition:transform .16s}
details[open]>summary:before{transform:rotate(45deg)}
.checks{display:grid;grid-template-columns:repeat(2,1fr);gap:0 24px;margin-top:14px}
.check{padding:14px 0;border-bottom:1px solid var(--line);font-size:14px}
.check small{display:block;margin:5px 0;color:var(--muted)}
.integration-summary{margin:12px 0 22px;padding:18px;background:#ffffff06;border:1px solid var(--line);border-radius:12px}
.integration-summary p{overflow-wrap:anywhere}
.integration-summary .command{margin:14px 0 10px}

/* ==== Guidance for non-technical users ==== */
.step-hint{margin:0 0 4px;font-size:16px;line-height:1.5;color:#fff}
.step-hint button,.step-hint a{margin-left:10px;min-height:44px;font-size:14px;vertical-align:middle}
.step-hint a{display:inline-flex;align-items:center;padding:10px 18px;border-radius:12px;text-decoration:none}
.wait-note{font-weight:600;color:#fff}
.scope-badge{display:inline-block;margin-bottom:6px;font-size:14px;font-style:normal;font-weight:600;padding:2px 10px;border:1px solid var(--accent-edge);border-radius:999px;color:var(--accent);background:#c79bf526}
#close[data-confirm=true]{color:var(--warn);border-color:#ffcf8a99;background:#ffcf8a1f}
#diagnostics>summary{font-size:14px;color:var(--muted)}
#diagnostics .hint,#diagnostics button{font-size:14px}
#no-file>summary{font-size:14px}
.technical>summary{font-size:14px;color:var(--muted)}

/* ==== Inline errors, login wait, folder counter ==== */
.inline-error{display:flex;align-items:flex-start;gap:12px;margin:16px 0 0;padding:14px 16px;border:1px solid #ffb09c99;border-radius:14px;background:#7a2a3a73;color:#ffe3da;font-size:15px;line-height:1.5;overflow-wrap:anywhere}
.inline-error svg{flex:none;width:22px;height:22px;margin-top:1px;color:#ffb09c}
.login-wait{display:flex;align-items:flex-start;gap:14px;margin:20px 0 0;padding:18px 20px;border:1px solid #d6b8ff80;border-radius:16px;background:#b98cf033}
.login-wait .loading-spinner{margin-top:3px}
.login-wait p{margin:0 0 10px;font-size:16px;color:#fff}
.login-wait #google-login{margin:0}
.folder-counter{position:sticky;top:0;z-index:2;margin:20px 0 0;padding:10px 14px;border:1px solid var(--glass-border);border-radius:12px;background:var(--solid-raised);font-size:15px;font-weight:600;color:#fff}

/* ==== Welcome, first question, help ==== */
.welcome{position:fixed;inset:0 0 0 var(--side);z-index:40;display:grid;place-items:center;padding:24px;overflow-y:auto;background:linear-gradient(135deg,#221040f2,#180731f7)}
.welcome-card{max-width:560px;width:100%;padding:36px;border:1px solid var(--glass-border);border-radius:24px;background:var(--solid-panel);box-shadow:inset 0 1px 0 #ffffff50,0 18px 45px -18px #080014e6}
.welcome-card h2{margin:0 0 18px;font-size:clamp(28px,3.4vw,38px);font-weight:500;letter-spacing:-.03em;line-height:1.15}
.welcome-card h2:focus,.welcome-card h2:focus-visible{outline:0}
.welcome-card ul{margin:0 0 26px;padding:0;list-style:none}
.welcome-card li{margin:0 0 12px;font-size:17px;line-height:1.55;color:#fff}
.ask-form{display:flex;gap:12px;align-items:stretch;margin:18px 0 14px}
.ask-form input{flex:1;min-width:0;font-size:16px}
.suggestions{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 20px}
.suggestions button{font-weight:500;text-align:left}
#ready .actions{margin-top:8px}
#ready>details{margin-top:20px}
.help-btn{box-sizing:border-box;height:44px;min-height:44px;padding:0 20px;font-size:14px;line-height:1}
dialog.help-dialog{width:calc(100% - 32px);max-width:640px;max-height:88dvh;overflow-y:auto;padding:26px;border:1px solid var(--glass-border);border-radius:20px;background:var(--solid-panel);color:#fff;box-shadow:0 24px 60px -20px #080014f2}
dialog.help-dialog::backdrop{background:#0b0220b8}
.help-dialog h2{margin:0 0 14px;font-size:24px;font-weight:500}
.help-dialog details{margin:0;padding:6px 0;border-top:1px solid var(--line)}
.help-dialog summary{font-size:16px;font-weight:500}
.help-dialog details p{margin:4px 0 12px;font-size:15px;color:var(--muted)}
.help-dialog .actions{margin-top:18px;justify-content:flex-end}

/* ==== Utilities ==== */
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
[hidden]{display:none!important}

/* ==== Media queries: desktop >=1100, tablet 700-1099, mobile <=699 ==== */
@media(max-width:1099px){
.app{display:block}
.sidebar{position:sticky;z-index:10;height:auto;display:grid;grid-template-columns:auto minmax(0,1fr) auto auto;grid-template-areas:"brand nav help theme" "steps steps steps steps";gap:4px 16px;align-items:center;padding:8px 24px 2px;overflow:visible;border-right:0;border-bottom:1px solid var(--glass-border);box-shadow:inset 0 -1px 0 #ffffff14,0 14px 30px -22px #080014cc}
.side-foot{display:contents}
.conn-section{display:block}
#runtime-version,.side-sep{display:none}
.conn-section #close{width:100%}
.help-btn{grid-area:help;justify-self:end;width:44px;min-width:44px;padding:0;font-size:0}
.help-btn:before{content:"?";font-size:20px;font-weight:700}
.theme-btn{grid-area:theme;justify-self:end;width:44px;min-width:44px;padding:0;border-radius:50%;margin-left:-8px}.theme-btn span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.app-nav{grid-area:nav;justify-self:center;width:100%;max-width:420px;flex-direction:row;gap:4px;padding:2px;border:1px solid var(--glass-border);border-radius:16px;background:#ffffff0f}
.app-nav .nav-item{flex:1;justify-content:center;min-height:44px;padding:8px 14px;border-radius:12px}
.app-nav .nav-item[aria-current=page]:before{display:none}
.steps{grid-area:steps;flex-direction:row;gap:6px;min-width:0}
.step{flex:none;width:auto;min-width:0;grid-template-columns:32px;gap:0;align-items:center;min-height:44px;padding:6px 8px;border-radius:12px}
.step[aria-selected=true]{flex:1 1 0;grid-template-columns:32px minmax(0,1fr);gap:10px}
.step:not([aria-selected=true]) .step-body,.step .state{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.step:not(:last-child)::after,.step:last-child::after,.step[data-state=done]::after{content:"";position:absolute;left:8px;right:8px;top:auto;bottom:2px;width:auto;height:3px;border-radius:3px;background:#ffffff26}
.step[data-state=done]::after{background:linear-gradient(90deg,var(--ok),var(--accent))}
.num{width:32px;height:32px;font-size:14px}
.step-body{padding-top:0}
.step-body strong{font-size:14px}
.step-body .sub{display:none}
.main{padding:32px 24px 48px}
.welcome{left:0}}
@media(max-width:699px){
.fields{grid-template-columns:1fr}
:root{--tabbar-h:64px}
.theme-btn{margin-left:-4px}
.sidebar{position:static;grid-template-columns:minmax(0,1fr) auto auto;grid-template-areas:"brand help theme" "steps steps steps";gap:6px 12px;padding:8px 16px;backdrop-filter:none;-webkit-backdrop-filter:none}
.app-nav{position:fixed;left:0;right:0;bottom:0;z-index:30;max-width:none;width:auto;gap:0;padding:6px 10px calc(6px + env(safe-area-inset-bottom));height:var(--tabbar-h);box-sizing:border-box;border:0;border-top:1px solid var(--glass-border);border-radius:0;background:linear-gradient(180deg,#3a225ae6,#25103fee);backdrop-filter:blur(24px) saturate(145%);-webkit-backdrop-filter:blur(24px) saturate(145%);box-shadow:0 -14px 34px -22px #080014e6}
.app-nav .nav-item{flex-direction:column;justify-content:center;gap:2px;min-height:48px;padding:4px 8px;font-size:14px;text-align:center}.app-nav .nav-label{flex:none}
.app-nav .nav-item[aria-current=page]:before{display:block;left:22%;right:22%;top:0;bottom:auto;width:auto;height:3px;border-radius:0 0 3px 3px}
.nav-badge{position:absolute;top:6px;right:calc(50% - 24px);width:10px;height:10px;padding:0;border:0;border-radius:50%;background:var(--warn);font-size:0;line-height:0;overflow:hidden}.nav-dot{position:absolute;top:6px;right:calc(50% - 24px)}
.main{padding:24px 16px calc(24px + var(--tabbar-h) + env(safe-area-inset-bottom))}
.actions .button-primary{flex:1 1 100%}
.panel>.field,.panel>form,.panel>fieldset,.panel>#specific,.panel>.actions,.panel>#progress{padding:24px 0}
.saved,.banner{padding:18px}
.split{align-items:start;flex-direction:column}
.actions button{flex:1}
.scopes,.checks{grid-template-columns:1fr}
.scope{min-height:0}
.drop-zone{padding:32px 16px}
.status{border-radius:18px}
.selection-box{flex-direction:row;align-items:center;gap:10px;padding:10px 14px}
.selection-box.has-selection{bottom:calc(var(--tabbar-h) + var(--status-h) + 24px + env(safe-area-inset-bottom))}
.selection-box .split{flex-direction:row;align-items:center;flex-wrap:nowrap;gap:6px;min-width:0}
.selection-box button{white-space:nowrap;padding:10px 12px;min-height:44px}
.selection-box .clear-extra{display:none}
.selection-box strong{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.selection-tags{display:none}
.sync-wrap{max-width:none}
.sync-wrap .hint{display:none}
.ask-form{flex-direction:column}
.welcome{padding:16px;padding-bottom:calc(16px + var(--tabbar-h))}.welcome-card{padding:24px}
.suggestions button{flex:1 1 100%}
dialog.help-dialog{width:100%;max-width:none;height:100dvh;max-height:none;margin:0;border-radius:0;border:0}
#sync{width:auto;padding:12px 16px}
#folders{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
#progress{padding:18px}
.selection-tag,.folder-open{min-height:44px}}
@media(max-width:420px){
.folder-pick{min-height:150px;padding:17px 14px 16px 14px}
.folder-pick strong{font-size:14px}
.folder-mark{padding:6px 12px}
.folder-open{padding:10px 14px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}.loading-spinner,.step[data-state=progress] .state:before,.status[data-busy=true] .dot{animation:none}.drop-zone{transition:none}}

/* ==== Flat surfaces: glass stays only on the sidebar ==== */
body{background:radial-gradient(ellipse at 12% 8%,#b6c6ef22,transparent 34%),radial-gradient(ellipse at 76% 28%,#af7de322,transparent 32%),linear-gradient(135deg,#221040,#180731 65%,#301249)}
.saved,.banner,.status,.selection-box,.drop-zone,.scope,.folder-tile,#progress,.integration-summary,.welcome-card,dialog.help-dialog,.secondary{background:var(--solid-panel);border-color:#ffffff6b;backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:none}
.secondary{background:var(--solid-raised)}.secondary:hover,.drop-zone:hover,.drop-zone[data-drag=true]{background:var(--solid-raised-hover)}
.welcome{background:#180731f2}
.folder-tile[data-selected=true],.scope:has(input:checked){background:#4b2d8f;border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
.folder-tile[data-selected=true]::after{content:"\2713";position:absolute;top:12px;right:12px;display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--accent);color:var(--accent-ink);font-size:16px;font-weight:700;pointer-events:none}

/* ==== Preparation card ==== */
.prep-card{text-align:center}
.prep-card .prep-visual{display:grid;place-items:center;margin:0 auto 12px}
.prep-card .prep-logo{display:block;width:clamp(36px,5vw,52px);max-width:100%;height:auto}
.prep-card .loading-heading{justify-content:center;margin:0 0 12px;font-size:clamp(22px,2.6vw,28px);font-weight:600;line-height:1.25;text-align:center}
.prep-card .metrics{justify-content:center}
#semantic-progress .metrics{flex-direction:column;align-items:center;gap:6px}
#semantic-documents{display:block;font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
#semantic-time{font-size:16px;color:var(--muted)}
.prep-card progress{display:block;height:8px;margin:20px auto;max-width:520px;border:0;border-radius:999px;background:#ffffff2e;overflow:hidden;-webkit-appearance:none;appearance:none}
.prep-card progress::-webkit-progress-bar{background:#ffffff2e;border-radius:999px}
.prep-card progress::-webkit-progress-value{background:linear-gradient(90deg,#6A38E8,#5BBBEC);border-radius:999px}
.prep-card progress::-moz-progress-bar{background:linear-gradient(90deg,#6A38E8,#5BBBEC);border-radius:999px}
.prep-card progress:indeterminate{background:linear-gradient(90deg,transparent,#6A38E8,#5BBBEC,transparent) -40% 0/40% 100% no-repeat,#ffffff2e;animation:prep-slide 2.2s ease-in-out infinite}
.prep-card progress:indeterminate::-webkit-progress-bar{background:transparent}
@keyframes prep-slide{to{background-position:140% 0}}
.prep-card .prep-note{display:flex;gap:12px;align-items:flex-start;max-width:520px;margin:20px auto;padding:12px 16px;border-radius:12px;background:#ffffff14;color:#fff;font-size:15px;font-weight:500;line-height:1.5;text-align:left}
.note-ico{flex:none;width:22px;height:22px;margin-top:1px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round}
.prep-card .button-primary{margin:8px 0 12px}
.prep-details{margin-top:16px;text-align:left}
@media(prefers-reduced-motion:reduce){.prep-card progress:indeterminate{animation:none;background-position:30% 0}}

/* ==== Quieter steps ==== */
#no-file{margin-top:12px;padding:0;border-top:0}
#no-file>summary{display:inline-flex;font-size:14px;color:var(--accent);text-decoration:underline;text-underline-offset:4px}
.scopes{grid-template-columns:repeat(3,minmax(0,1fr))}
.scopes .scope:first-child{grid-column:1/-1}
.scope{min-height:0}
.help-dialog details .actions{margin-top:8px;justify-content:flex-start}
@media(max-width:699px){.scopes{grid-template-columns:1fr}}
html[data-theme=light] #no-file>summary{color:#5a2cc8}

/* ==== Sidebar always keeps help and theme visible on desktop; header stays compact on tablet/mobile ==== */
input,select,textarea,.secondary,.folder-tile{border-color:#ffffff6b}
@media(min-width:1100px){
 .sidebar>*{flex-shrink:0}
 .steps{gap:4px}
 .step{grid-template-columns:minmax(0,1fr);min-height:44px;padding:8px 12px;border-radius:10px}
 .step-body{padding:0;gap:4px;overflow-wrap:anywhere}
 .step-body strong{font-size:15px;font-weight:600}
 .step .state{margin:0;padding:2px 8px;font-size:12px;max-width:100%}
 .step:not(:last-child)::after{content:none}
}
@media(min-width:1100px) and (max-height:900px){.sidebar{gap:14px;padding:16px 20px}.side-sep{margin:-2px 0}}
@media(max-width:1099px){.sidebar #side-conn{display:none}}

/* ==== Theme toggle and light theme. Contract shared with the chat page: data-theme ('light'|'dark') on <html>, choice in localStorage['dw-theme'], applied by an inline script in the head. ==== */
.theme-btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;box-sizing:border-box;height:44px;min-height:44px;padding:0 20px;font-size:14px;line-height:1}
.theme-btn svg{width:20px;height:20px;flex:none;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.theme-btn .ico-moon{display:none}
html[data-theme=light] .theme-btn .ico-sun{display:none}html[data-theme=light] .theme-btn .ico-moon{display:block}
html[data-theme=light]{color:#260d44;background:#f4effd;color-scheme:light;--accent:#6A38E8;--accent-hover:#5a2bd0;--accent-ink:#fff;--accent-edge:#6A38E8;--muted:#4f3870;--line:#260d4426;--glass-border:#8466d0;--focus:#4b1fb8;--error:#9b1c10;--ok:#14663a;--warn:#8a4300;--solid-step:#e6dafc;--solid-step-hover:#efe6ff;--solid-step-active:#e0d2fb;--solid-panel:#fff;--solid-raised:#fff;--solid-raised-hover:#ece2ff;--solid-selected:#e6dafc;--solid-side:#f7f3ff}
html[data-theme=light] body{background:radial-gradient(ellipse at 12% 8%,#d9d0f865,transparent 36%),radial-gradient(ellipse at 80% 24%,#e2cffa66,transparent 34%),linear-gradient(135deg,#f7f3ff,#efe7fc 70%,#f4eeff)}
html[data-theme=light] a,html[data-theme=light] .eyebrow,html[data-theme=light] .drop-zone svg,html[data-theme=light] .scope-icon,html[data-theme=light] .folder-pick svg,html[data-theme=light] .link-symbol{color:#5a2cc8}
html[data-theme=light] button:not(.step){box-shadow:0 5px 14px -8px #4a2a8a99}
html[data-theme=light] .secondary{background:#fff;border-color:#8466d0;color:#260d44;box-shadow:none;backdrop-filter:none;-webkit-backdrop-filter:none}
html[data-theme=light] .secondary:hover{background:#ece2ff}
html[data-theme=light] .button-primary,html[data-theme=light] #google-login{background:#6A38E8;color:#fff;box-shadow:0 8px 20px -12px #4a2a8a99}
html[data-theme=light] .button-primary:hover{background:#5a2bd0}
html[data-theme=light] .brand-mark svg{filter:drop-shadow(0 0 1px rgba(38,13,68,.4)) drop-shadow(0 2px 4px rgba(106,56,232,.28))}
html[data-theme=light] .sidebar{background:linear-gradient(180deg,#fff,#f3ecff);border-color:#260d4426;backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:none}
html[data-theme=light] .app-nav .nav-item,html[data-theme=light] .step,html[data-theme=light] .num,html[data-theme=light] .step-hint,html[data-theme=light] .wait-note,html[data-theme=light] .drop-title,html[data-theme=light] .folder-pick,html[data-theme=light] .link-tile,html[data-theme=light] .login-wait p,html[data-theme=light] .folder-counter,html[data-theme=light] .welcome-card li,html[data-theme=light] dialog.help-dialog,html[data-theme=light] .folder-mark{color:#260d44}
html[data-theme=light] .app-nav .nav-item:hover,html[data-theme=light] .step:hover,html[data-theme=light] .folder-pick:hover,html[data-theme=light] .link-tile:hover{background:#6a38e81a}
html[data-theme=light] .app-nav .nav-item[aria-current=page],html[data-theme=light] .step[aria-selected=true]{background:#e6dafc;border-color:#8466d0;box-shadow:none}
html[data-theme=light] .app-nav .nav-item[aria-current=page]:before{background:#6A38E8}
html[data-theme=light] .nav-badge{background:#b45309}html[data-theme=light] .nav-dot{background:#15803d;box-shadow:0 0 0 3px #15803d33}
html[data-theme=light] .side-sep{background:#260d4426}
html[data-theme=light] #presence-button:hover{background:#6a38e81a;color:#260d44}
html[data-theme=light] #presence-button:before,html[data-theme=light] #connection:before{background:#7a6694}
html[data-theme=light] #presence-button[data-proof=ok]:before,html[data-theme=light] #connection[data-state=ok]:before{background:#15803d}
html[data-theme=light] #presence-button[data-proof=failed]:before{background:#b45309}
html[data-theme=light] .saved,html[data-theme=light] .banner{background:#fff;border-color:#260d4426;backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:0 12px 28px -22px #4a2a8a73}
html[data-theme=light] .step:not([data-state=done])::after{background:#260d4426}
html[data-theme=light] .num{background:#fff;border-color:#8466d0}
html[data-theme=light] .step[aria-selected=true] .num{background:#6A38E8;border-color:#6A38E8;color:#fff}
html[data-theme=light] .step[data-state=done] .num{background:#e3f5ea;border-color:#14663a;color:#14663a}
html[data-theme=light] .step .state{color:#260d44;border-color:#8466d0;background:#fff}
html[data-theme=light] .step[data-state=progress] .state{color:#3b1a85;border-color:#8466d0;background:#e6dafc}
html[data-theme=light] .step[data-state=progress] .state:before,html[data-theme=light] .loading-spinner{border-color:#260d4430;border-top-color:#6A38E8}
html[data-theme=light] .step[data-state=done] .state{color:#14663a;border-color:#14663a;background:#e3f5ea}
html[data-theme=light] .step[data-state=attention] .state{color:#7a3b00;border-color:#b45309;background:#fff3dc}
html[data-theme=light] .command{background:#f4effd;border-color:#b9a6e6;color:#260d44}
html[data-theme=light] input,html[data-theme=light] select,html[data-theme=light] textarea{background:#fff;color:#260d44;border-color:#8466d0;box-shadow:none}
html[data-theme=light] input::placeholder,html[data-theme=light] textarea::placeholder{color:#6b5585}
html[data-theme=light] select option{background:#fff;color:#260d44}
html[data-theme=light] input[type=radio],html[data-theme=light] progress{accent-color:#6A38E8}
html[data-theme=light] .drop-zone{background:#fff;border-color:#8466d0;backdrop-filter:none;-webkit-backdrop-filter:none}
html[data-theme=light] .drop-zone:hover,html[data-theme=light] .drop-zone[data-drag=true]{background:#ece2ff;border-color:#6A38E8}
html[data-theme=light] .drop-file{color:#14663a}
html[data-theme=light] .scope{background:#fff;border-color:#b9a6e6}html[data-theme=light] .scope:hover{background:#f7f2ff}
html[data-theme=light] .scope:has(input:checked){background:#ece2ff;border-color:#6A38E8}
html[data-theme=light] .scope-badge{color:#5a2cc8;background:#ece2ff;border-color:#8466d0}
html[data-theme=light] .status{background:#fff;border-color:#8466d0;color:#260d44;backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:0 10px 24px -18px #4a2a8a80}
html[data-theme=light] .dot{background:#7a6694}
html[data-theme=light] .status[data-error=true]{background:#fdecea;border-color:#b42318;color:#7a1208}html[data-theme=light] .status[data-error=true] .dot{background:#b42318}
html[data-theme=light] .status[data-busy=true] .dot{background:transparent;border-color:#260d4430;border-top-color:#6A38E8}
html[data-theme=light] .folder-tile{background:#fff;border-color:#b9a6e6;box-shadow:none}
html[data-theme=light] .folder-tile[data-selected=true],html[data-theme=light] .link-tile[aria-expanded=true]{background:#ece2ff;border-color:#6A38E8}
html[data-theme=light] .folder-mark{background:#fff;border-color:#8466d0}
html[data-theme=light] .folder-tile[data-selected=true] .folder-mark{background:#6A38E8;border-color:#6A38E8;color:#fff}
html[data-theme=light] .folder-open{background:#f7f2ff;border-top-color:#cdbdf0;color:#260d44}html[data-theme=light] .folder-open:hover{background:#ece2ff}
html[data-theme=light] .link-tile{box-shadow:none!important}
html[data-theme=light] .selection-box{background:#fff;border-color:#8466d0;backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:0 12px 28px -20px #4a2a8a80}
html[data-theme=light] #progress{background:#fff;border-color:#cdbdf0}
html[data-theme=light] .integration-summary{background:#faf7ff;border-color:#cdbdf0}
html[data-theme=light] #close[data-confirm=true]{color:#7a3b00;border-color:#b45309;background:#fff3dc}
html[data-theme=light] .inline-error{background:#fdecea;border-color:#b42318;color:#7a1208}html[data-theme=light] .inline-error svg{color:#b42318}
html[data-theme=light] .login-wait{background:#ece2ff;border-color:#8466d0}
html[data-theme=light] .welcome{background:#f4effdf5}
html[data-theme=light] .welcome-card{background:#fff;border-color:#cdbdf0;box-shadow:0 18px 45px -24px #4a2a8a80}
html[data-theme=light] dialog.help-dialog{background:#fff;border-color:#cdbdf0;box-shadow:0 30px 80px -24px #260d4466}html[data-theme=light] dialog.help-dialog::backdrop{background:#260d4499}
/* light: flat surfaces, subtle background, preparation card */
html[data-theme=light] body{background:radial-gradient(ellipse at 12% 8%,#d9d0f833,transparent 36%),radial-gradient(ellipse at 80% 24%,#e2cffa33,transparent 34%),linear-gradient(135deg,#f7f3ff,#f1eaff 70%,#f6f1ff)}
html[data-theme=light] .saved,html[data-theme=light] .banner,html[data-theme=light] .scope,html[data-theme=light] .folder-tile,html[data-theme=light] #progress,html[data-theme=light] .integration-summary,html[data-theme=light] .welcome-card,html[data-theme=light] dialog.help-dialog,html[data-theme=light] .status,html[data-theme=light] .selection-box,html[data-theme=light] .drop-zone{background:#fff;border-color:#8466d0;box-shadow:none}
html[data-theme=light] .status[data-error=true]{background:#fdecea;border-color:#b42318}
html[data-theme=light] .welcome{background:#f4effdf5}
html[data-theme=light] .folder-tile[data-selected=true],html[data-theme=light] .scope:has(input:checked){background:#ddd0fb;border-color:#6A38E8;box-shadow:inset 0 0 0 1px #6A38E8}
html[data-theme=light] .folder-tile[data-selected=true]::after{background:#6A38E8;color:#fff}
html[data-theme=light] .prep-ring{border-color:#260d4426;border-top-color:#6A38E8}
html[data-theme=light] .prep-card progress,html[data-theme=light] .prep-card progress::-webkit-progress-bar{background-color:#260d4426}
html[data-theme=light] .prep-card progress:indeterminate{background:linear-gradient(90deg,transparent,#6A38E8,#5BBBEC,transparent) -40% 0/40% 100% no-repeat,#260d4426}
html[data-theme=light] .prep-card .prep-note{background:#ece2ff;color:#260d44}

@media(max-width:1099px){html[data-theme=light] .sidebar{box-shadow:0 10px 24px -22px #4a2a8a80}html[data-theme=light] .app-nav{background:#f4effd;border-color:#8466d066}html[data-theme=light] .step:not(:last-child)::after,html[data-theme=light] .step:last-child::after{background:#260d4426}}
@media(max-width:699px){html[data-theme=light] .app-nav{background:#fffffff2;border-color:#260d4426;box-shadow:0 -12px 30px -22px #4a2a8a80}}

/* ==== Fallbacks: opaque surfaces without backdrop-filter or with reduced transparency ==== */
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){
.sidebar{background:var(--solid-side)}
.step:hover{background:var(--solid-step-hover)}
.step[aria-selected=true]{background:var(--solid-step-active)}
.saved,.banner,#progress{background:var(--solid-panel)}
.status,.selection-box,.secondary,.integration-summary,.folder-tile,.drop-zone,.scope{background:var(--solid-raised)}
.secondary:hover{background:var(--solid-raised-hover)}
#presence-button,#presence-button:hover{background:none}
.scope:has(input:checked),.folder-tile[data-selected=true]{background:var(--solid-selected)}
@media(max-width:699px){.app-nav{background:#2e1848;backdrop-filter:none;-webkit-backdrop-filter:none}}}
@media(prefers-reduced-transparency:reduce){
.sidebar,.saved,.banner,.secondary,.drop-zone,.status,.selection-box{backdrop-filter:none;-webkit-backdrop-filter:none}
.sidebar{background:var(--solid-side)}
.step:hover{background:var(--solid-step-hover)}
.step[aria-selected=true]{background:var(--solid-step-active)}
.saved,.banner,#progress{background:var(--solid-panel)}
.status,.selection-box,.secondary,.integration-summary,.folder-tile,.drop-zone,.scope{background:var(--solid-raised)}
.secondary:hover{background:var(--solid-raised-hover)}
#presence-button,#presence-button:hover{background:none}
.scope:has(input:checked),.folder-tile[data-selected=true]{background:var(--solid-selected)}
@media(max-width:699px){.app-nav{background:#2e1848;backdrop-filter:none;-webkit-backdrop-filter:none}}}
/* Workspace and setup share a quiet, paper-like application shell. */
:root{
 --workspace-bg:#191526;--workspace-rail:#201a2f;--workspace-surface:#241e34;
 --workspace-edge:#514665;--workspace-soft:#d6cbe7;--workspace-accent:#cdb2ff;
}
html[data-theme=light]{
 --workspace-bg:#f7f6fb;--workspace-rail:#eeebf6;--workspace-surface:#fff;
 --workspace-edge:#d8cfe8;--workspace-soft:#554768;--workspace-accent:#6335c0;
}
body,html[data-theme=light] body{background:var(--workspace-bg)}
.sidebar,html[data-theme=light] .sidebar{background:var(--workspace-rail);border-color:var(--workspace-edge);box-shadow:none;backdrop-filter:none;-webkit-backdrop-filter:none}
.main{padding:clamp(24px,5vw,72px) clamp(20px,5vw,72px) 44px}
.main-inner{max-width:1000px}
body .app-nav button.nav-item{width:100%;justify-content:flex-start;background:transparent;box-shadow:none;text-align:left}
.app-nav .nav-item{border-radius:10px;padding:10px 14px;gap:11px;color:#fff}
.app-nav .nav-item[aria-current=page]{background:var(--workspace-surface);border-color:var(--workspace-edge);box-shadow:none;color:#fff}
.app-nav .nav-item[aria-current=page]:before{width:3px;background:var(--workspace-accent)}
.app-nav #presence-button{padding:10px 14px;min-height:48px;border:1px solid transparent;border-radius:10px;color:#fff;font-size:15px;font-weight:500;gap:11px}
.app-nav #presence-button:hover{background:#ffffff14;color:#fff}
.app-nav #presence-button[aria-current=page]{background:var(--workspace-surface);border-color:var(--workspace-edge);font-weight:600}
#presence-button:before{content:none}
#presence-button[aria-current=page]:before{content:"";position:absolute;left:5px;top:12px;bottom:12px;width:3px;border-radius:3px;background:var(--workspace-accent)}
html[data-theme=light] .app-nav .nav-item,html[data-theme=light] .app-nav #presence-button{color:#260d44}
html[data-theme=light] .app-nav #presence-button:hover{background:#6a38e81a;color:#260d44}
html[data-theme=light] .app-nav .nav-item[aria-current=page],html[data-theme=light] .app-nav #presence-button[aria-current=page]{background:#fff;border-color:var(--workspace-edge);color:#260d44}
.workspace-head{display:flex;justify-content:space-between;align-items:flex-end;gap:20px;flex-wrap:wrap;margin:0 0 24px}
.workspace-head h1{font-size:clamp(28px,4vw,42px);font-weight:650;letter-spacing:-.035em;line-height:1.1;margin:0}
.workspace-head p{color:var(--workspace-soft);margin:8px 0 0;max-width:58ch}
.workspace-head .button-primary{flex:none;gap:12px;min-height:46px;padding:10px 20px;border-radius:12px}
.search-work{border:1px solid var(--workspace-edge);border-top:3px solid var(--workspace-accent);border-radius:14px;background:var(--workspace-surface);padding:0 clamp(18px,3vw,26px)}
.search-actions{display:flex;justify-content:space-between;align-items:center;gap:14px 20px;flex-wrap:wrap;padding:20px 0}
.search-actions h2{font-size:19px;line-height:1.3;margin:0}
.search-actions p{font-size:14px;color:var(--workspace-soft);margin:4px 0 0}
.search-actions .actions{margin:0;gap:8px}
.search-actions button,.prep-details button{border-radius:10px;padding:9px 14px;box-shadow:none}
.overview-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:16px}
.overview-card{display:flex;flex-direction:column;gap:12px;padding:18px 20px;border:1px solid var(--workspace-edge);border-radius:14px;background:var(--workspace-surface)}
.overview-card-head{display:flex;align-items:center;justify-content:space-between;gap:10px}
.overview-card-head h2{margin:0;font-size:15px;font-weight:650;letter-spacing:-.01em}
.overview-card p{margin:0;font-size:13.5px;line-height:1.5;color:var(--workspace-soft)}
.ai-pills{display:flex;flex-wrap:wrap;gap:8px}
.ai-pill{flex:1 1 auto;min-height:38px;padding:7px 12px;border:1px solid var(--workspace-edge);border-radius:10px;background:transparent;color:var(--workspace-soft);font-size:13.5px;font-weight:600;box-shadow:none!important;display:inline-flex;align-items:center;justify-content:center;gap:7px}
.ai-pill:hover{background:#ffffff12;color:#fff}
.ai-pill[aria-pressed=true]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
.ai-pill-dot{width:7px;height:7px;border-radius:50%;background:#9b8eb0;flex:none}
.ai-pill[data-installed=true] .ai-pill-dot{background:var(--ok)}
.ai-pill[aria-pressed=true] .ai-pill-dot{background:currentColor}
html[data-theme=light] .ai-pill{color:#4f3870;background:#faf8ff}
html[data-theme=light] .ai-pill:hover{background:#ece2ff;color:#260d44}
html[data-theme=light] .ai-pill[aria-pressed=true]{background:#6A38E8;border-color:#6A38E8;color:#fff}
.overview-folder-chips{display:flex;flex-wrap:wrap;gap:6px}
.overview-folder-chip{display:inline-flex;align-items:center;gap:6px;max-width:100%;padding:4px 10px;border:1px solid var(--workspace-edge);border-radius:999px;background:#ffffff0d;font-size:12.5px;font-weight:500;color:#fff;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
html[data-theme=light] .overview-folder-chip{background:#f3ecff;color:#260d44}
.overview-card-foot{margin-top:auto;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.overview-card-foot button{min-height:36px;padding:7px 14px;border-radius:10px;font-size:13.5px;box-shadow:none}
.config-card{padding:20px 22px;border:1px solid var(--workspace-edge);border-radius:14px;background:var(--workspace-surface);margin-bottom:16px}
.config-card h3{margin:0 0 6px;font-size:16px;font-weight:650}
.config-card>p{margin:0 0 14px;font-size:14px;color:var(--workspace-soft)}
.connected-pill{display:inline-flex;align-items:center;gap:8px;padding:6px 12px;border-radius:999px;background:#bbefce22;border:1px solid #bbefce66;color:var(--ok);font-size:13px;font-weight:600;margin-bottom:12px}
html[data-theme=light] .connected-pill{background:#e3f5ea;border-color:#14663a66;color:#14663a}
.reconnect-details{margin-top:8px;padding-top:10px;border-top:1px solid var(--line)}
.reconnect-details summary{min-height:38px;font-weight:600;color:var(--accent)}
.folder-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.folder-toolbar h3{margin:0;font-size:18px;font-weight:600}
.folder-toolbar-sub{margin:4px 0 0;font-size:13.5px;color:var(--workspace-soft)}
#folder-path{display:flex;align-items:center;flex-wrap:wrap;gap:4px;margin-top:14px;padding:8px 12px;border:1px solid var(--workspace-edge);border-radius:10px;background:var(--workspace-surface)}
#folder-path button{min-height:32px;padding:4px 10px;border-radius:8px;font-size:13px;background:transparent;border-color:transparent;box-shadow:none}
#folder-path button:hover{background:#ffffff14}
html[data-theme=light] #folder-path button:hover{background:#ece2ff}
.crumb-sep{color:var(--workspace-soft);font-size:14px;user-select:none;padding:0 2px}
.folder-pick{min-height:112px;padding:16px 16px 14px}
.folder-pick svg{width:34px;height:28px;margin-bottom:10px}
.folder-mark{min-height:30px;margin-top:10px;padding:4px 12px;font-size:13px}
.folder-open{min-height:38px;padding:8px 16px;font-size:13px}
.link-tile{min-height:150px}
.scopes{gap:10px;margin:16px 0 0}
.scope{padding:14px 16px;gap:8px;border-radius:14px}
.scope-icon{width:26px;height:26px}
.scope strong{font-size:15px}
.scope small{font-size:13px;margin-top:2px}
.check{display:flex;flex-direction:column;gap:4px;padding:12px 14px;border:1px solid var(--workspace-edge);border-radius:10px;background:#ffffff06}
.check.is-ok{border-color:#bbefce55}
.check.is-warn{border-color:#ffcf8a66}
.checks{gap:10px;margin-top:16px}
html[data-theme=light] .check{background:#faf8ff}
html[data-theme=light] .check.is-ok{border-color:#14663a55}
html[data-theme=light] .check.is-warn{border-color:#b4530966}
@media(max-width:860px){.overview-grid{grid-template-columns:1fr}}
#semantic-progress,html[data-theme=light] #semantic-progress{border:0;border-top:1px solid var(--workspace-edge);border-radius:0;background:transparent;box-shadow:none;backdrop-filter:none;margin:0;padding:20px 0;text-align:left}
#semantic-progress .loading-heading{justify-content:flex-start;text-align:left;font-size:19px;font-weight:650;margin:0 0 7px}
#semantic-progress .metrics{justify-content:flex-start;align-items:baseline;flex-flow:row wrap;gap:4px 16px;font-variant-numeric:tabular-nums}
#semantic-time{color:var(--workspace-soft);font-size:14px}
#semantic-progress progress{max-width:none;width:100%;height:5px;margin:14px 0}
#semantic-progress .prep-note{background:none;color:var(--workspace-soft);margin:8px 0;padding:0;max-width:60ch;font-weight:400;font-size:14px}
#semantic-progress .note-ico{display:none}
#semantic-progress #semantic-spinner{display:inline-block;flex:none}
#semantic-progress .prep-details{border:0;margin:10px 0 0;padding:0;max-width:none}
.prep-details summary,.external-ai summary{min-height:44px;padding-block:10px;font-weight:600}
.prep-details #semantic-stage{margin-top:0}
.external-ai{margin-top:24px;border-block:1px solid var(--workspace-edge)}
.external-ai details{padding:6px 0}
#support-view #diagnostics{border:1px solid var(--workspace-edge);padding:16px 20px;border-radius:8px;background:var(--workspace-surface)}
#settings-view .panel{box-shadow:none}
#settings-view .panel-head>.eyebrow,#settings-view .panel-head .eyebrow,.step .sub,.step .num{display:none}
#settings-view .workspace-head{margin-bottom:16px}
#settings-view .panel-head{padding-bottom:clamp(16px,3vh,28px)}
#settings-view .panel-head h2{font-size:clamp(24px,3vw,36px)}
#account-form{max-width:34rem}
#account-form .fields{grid-template-columns:minmax(0,1fr);gap:16px}
#assistant-fixed{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:0}
body[data-view=home] .status:not([data-error=true]):not([data-busy=true]){display:none}
body[data-view=support] .status:not([data-error=true]):not([data-busy=true]){display:none}
body[data-view=home] footer{margin-top:24px}
@media(max-width:1099px){
 body .app-nav button.nav-item{width:auto}
 .app-nav .nav-item{justify-content:center}
}
@media(max-width:699px){
 .main{padding:24px 16px 110px}
 .workspace-head{align-items:flex-start;gap:14px;margin-bottom:20px}
 .workspace-head .button-primary{width:100%}
 .search-actions{align-items:stretch;flex-direction:column}
 .search-actions .actions{flex-wrap:wrap}
 .app-nav .nav-dot,.app-nav .nav-badge{display:none!important}
 .app-nav button.nav-item,.app-nav a.nav-item{font-size:13px;padding-inline:6px;white-space:nowrap;justify-content:center}
}
/* Keep navigation and setup controls usable at the width of the app window. */
.app-nav .nav-item,.workspace-head>div,.search-actions>div,.folder-tile{min-width:0}
.side-foot{flex-shrink:0}
.workspace-head p,.status,.folder-title,.prep-details,.scope-summary{overflow-wrap:anywhere}
@media(max-width:1099px){
 .steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
 .steps .step,.steps .step[aria-selected=true]{display:flex;align-items:stretch;width:100%;padding:8px}
 .steps .step .step-body{position:static;width:auto;height:auto;overflow:visible;clip-path:none;white-space:normal;overflow-wrap:anywhere;text-align:center;flex:1}
 .steps .step .state{display:none}
 .app-nav{max-width:none}
 .app-nav .nav-item{padding-inline:8px}
}
@media(min-width:700px) and (max-width:939px){
 .sidebar{grid-template-areas:"brand brand help theme" "nav nav nav nav" "steps steps steps steps";gap:6px 12px}
 .app-nav{justify-self:stretch}
}
@media(max-width:699px){
 .brand{white-space:normal;line-height:1.15;min-width:0}
 .app-nav{height:auto;min-height:var(--tabbar-h);display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr)}
 .app-nav button.nav-item,.app-nav a.nav-item{width:100%;white-space:normal;text-align:center;overflow-wrap:anywhere}
 .selection-box.has-selection{position:static}
 .steps .step-body strong{font-size:13px}
 #settings-view .panel{min-width:0}
 .search-actions .actions button{flex-basis:100%}
}
@media(max-width:380px){
 .sidebar{padding-inline:12px;column-gap:8px}
 .brand{gap:7px;font-size:15px}
 .brand-mark{width:29px;height:29px}
 #folders{grid-template-columns:minmax(0,1fr)}
 .app-nav{padding-inline:4px}
}
@media(max-height:550px) and (min-width:700px) and (max-width:1099px){
 .sidebar{position:static}
}
</style><script nonce="__SESSION__">(function(){var t=null;try{t=localStorage.getItem('dw-theme');}catch(e){t=null;}if(t!=='light'&&t!=='dark'){t=(window.matchMedia&&window.matchMedia('(prefers-color-scheme: light)').matches)?'light':'dark';}document.documentElement.setAttribute('data-theme',t);})();</script></head><body><div class="app">
<aside class="sidebar"><div class="brand"><span class="brand-mark"><svg viewBox="80 115 1770 1700" aria-hidden="true"><rect x="90" y="445" width="338" height="337" rx="38" fill="#6A38E8"/><path fill="#5BBBEC" d="M1077 163A38 38 0 0 1 1135 130L1678 421C1780 476 1840 580 1840 693V1110C1840 1040 1795 975 1732 941L1118 614C1095 601 1077 575 1077 547Z"/><path fill="#6A38E8" d="M689 913H1039A38 38 0 0 1 1077 951V1273C1077 1305 1112 1325 1135 1307L1728 990C1745 981 1748 957 1732 941C1795 975 1840 1040 1840 1110V1240C1840 1352 1778 1457 1678 1510L1135 1800C1112 1812 1077 1795 1077 1768V1376C1077 1355 1060 1338 1039 1338H689A38 38 0 0 1 651 1300V951A38 38 0 0 1 689 913Z"/></svg></span>Documenta Works</div>
<nav class="app-nav" aria-label="Seções">
<button type="button" class="nav-item" id="nav-home"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg><span class="nav-label">Visão geral</span></button>
<a class="nav-item" href="chat/" id="nav-chat"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg><span class="nav-label">Conversa</span><span class="nav-badge" id="nav-badge"></span><span class="nav-dot" role="img" aria-label="Busca pronta"></span></a>
<button type="button" class="nav-item" id="nav-settings" aria-current="page"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg><span class="nav-label">Configuração</span></button>
<button type="button" class="nav-item" id="presence-button" aria-label="Ferramentas para a TI"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z"/><path d="M9.5 12.2l1.8 1.8 3.5-3.8"/></svg><span class="nav-label">Ajuda da TI</span></button>
</nav>
<div class="steps" id="setup-steps" role="tablist" aria-label="Etapas de configuração" aria-orientation="vertical">
<button class="step" role="tab" id="tab1" aria-controls="panel1" aria-selected="true" data-tab="1"><span class="num" aria-hidden="true">01</span><span class="step-body"><small class="sr-only">Passo 01</small><strong>Configuração da empresa</strong><span class="sub">Envie o arquivo da TI</span><span class="state" id="state1">Pendente</span></span></button>
<button class="step" role="tab" id="tab2" aria-controls="panel2" aria-selected="false" data-tab="2" tabindex="-1"><span class="num" aria-hidden="true">02</span><span class="step-body"><small class="sr-only">Passo 02</small><strong>Sua conta Google</strong><span class="sub">Conecte sua conta</span><span class="state" id="state2">Pendente</span></span></button>
<button class="step" role="tab" id="tab3" aria-controls="panel3" aria-selected="false" data-tab="3" tabindex="-1"><span class="num" aria-hidden="true">03</span><span class="step-body"><small class="sr-only">Passo 03</small><strong>Pastas do Drive</strong><span class="sub">Escolha onde buscar</span><span class="state" id="state3">Pendente</span></span></button>
</div>
<div class="side-foot" id="side-foot"><div class="side-conn" id="side-conn"><span id="connection">Google não conectado</span><button class="secondary" id="close">Fechar aplicativo</button><span id="runtime-version"></span></div><button class="secondary help-btn" id="help-btn" type="button" aria-label="Precisa de ajuda?" aria-haspopup="dialog">Precisa de ajuda?</button><button id="theme-toggle" class="secondary theme-btn" type="button" aria-label="Usar tema claro" aria-pressed="false"><svg class="ico-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/></svg><svg class="ico-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg><span id="theme-label">Tema claro</span></button></div></aside>
<main class="main"><div class="main-inner">
<div class="status" role="status" aria-live="polite" id="status"><span class="dot"></span><span id="message">Carregando sua configuração…</span></div>
<section id="workspace" hidden aria-labelledby="workspace-title">
<header class="workspace-head">
  <div><h1 id="workspace-title" tabindex="-1">Busca nos documentos</h1><p id="workspace-subtitle">Consulte os arquivos das pastas conectadas ao Google Drive.</p></div>
  <a class="button-primary" id="workspace-chat" href="chat/">Abrir conversa <span aria-hidden="true">↗</span></a>
</header>
<div id="workspace-sync"></div>
<section class="search-work" aria-label="Estado da busca">
<div id="saved" class="search-actions" hidden>
  <div><h2 id="search-summary">Sua busca</h2><p id="saved-info">Acesso ainda não verificado nesta sessão.</p></div>
  <div class="actions">
    <button type="button" id="restore">Conferir acesso</button>
    <button type="button" id="prepare-semantic">Preparar busca</button>
    <button type="button" class="secondary" id="refresh-inventory" title="Busca apenas arquivos novos ou alterados recentemente">Atualizar documentos</button>
    <button type="button" class="secondary" id="rescan-inventory" title="Relê todas as pastas escolhidas do zero">Revarrer pastas</button>
  </div>
</div>
<section class="saved prep-card" id="semantic-progress" hidden aria-labelledby="semantic-title" data-state="active">
<h2 class="loading-heading" aria-live="polite"><span class="loading-spinner" id="semantic-spinner" aria-hidden="true"></span><span id="semantic-title">Preparando a busca nos seus documentos…</span></h2>
<div class="metrics"><span id="semantic-documents"></span><span id="semantic-time"></span></div>
<progress id="semantic-bar" aria-label="Documentos preparados"></progress>
<p class="hint wait-note prep-note" id="semantic-away"><svg class="note-ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.5"/></svg><span>Pode continuar usando o computador. Deixe esta janela aberta (pode minimizar); avisaremos aqui quando terminar.</span></p>
<details class="prep-details"><summary>Ver detalhes</summary><p id="semantic-stage" role="status" aria-live="polite"></p><span id="semantic-chunks"></span><p class="hint" id="semantic-detail"></p><p class="hint" id="semantic-wait"></p></details>
</section>
</section>
<div class="overview-grid" id="overview-cards" hidden>
  <section class="overview-card" aria-labelledby="overview-ai-title">
    <div class="overview-card-head"><h2 id="overview-ai-title">Ferramenta de IA</h2></div>
    <p id="overview-ai-hint">Troque de IA quando quiser — sua conta Google e suas pastas continuam salvas.</p>
    <div class="ai-pills" id="overview-ai-pills" role="group" aria-label="Escolher ferramenta de IA">
      <button type="button" class="ai-pill" data-ai="codex" aria-pressed="false"><span class="ai-pill-dot" aria-hidden="true"></span>Codex</button>
      <button type="button" class="ai-pill" data-ai="claude-code" aria-pressed="false"><span class="ai-pill-dot" aria-hidden="true"></span>Claude Code</button>
      <button type="button" class="ai-pill" data-ai="kiro" aria-pressed="false"><span class="ai-pill-dot" aria-hidden="true"></span>Kiro</button>
    </div>
  </section>
  <section class="overview-card" aria-labelledby="overview-folders-title">
    <div class="overview-card-head"><h2 id="overview-folders-title">Pastas na busca</h2></div>
    <p id="overview-folders-summary">Nenhuma pasta configurada ainda.</p>
    <div class="overview-folder-chips" id="overview-folder-chips"></div>
    <div class="overview-card-foot"><button type="button" class="secondary" id="overview-change-folders">Alterar pastas</button></div>
  </section>
</div>
<div id="ready" class="external-ai" hidden><details id="advanced-ai"><summary>Usar em outra IA (avançado)</summary><p id="ready-text">Sua busca está pronta. Abra sua IA e peça para usar o documenta-works.</p><code class="command" id="command">Use o agente documenta-works para localizar um documento.</code><div class="actions"><button id="copy-command">Copiar instrução</button><button class="secondary" id="back-folders">Revisar pastas</button></div><p class="hint">Se a sua IA pedir permissão para usar o Documenta Works, aprove.</p></details></div>
</section>
<section id="settings-view" aria-labelledby="settings-title">
<div class="workspace-head"><div><h1 id="settings-title" tabindex="-1">Configuração</h1><p>Conecte seu Google Drive e escolha as pastas da busca.</p></div></div>
<div class="panel" role="tabpanel" id="panel1" aria-labelledby="tab1"><div class="panel-head"><div><p class="eyebrow">Passo 1 de 3</p><h2>Comece pelo arquivo da sua empresa</h2><div class="step-hint" id="hint1"></div><p id="context-notice" class="hint" hidden>Alguns campos foram preenchidos pela sua IA. Confira antes de avançar.</p><p>Use o arquivo de configuração que a TI enviou.</p></div></div><div class="field"><label for="company-file">Arquivo de configuração</label><div class="drop-zone" id="drop-zone"><svg viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 4H11a3 3 0 0 0-3 3v26a3 3 0 0 0 3 3h18a3 3 0 0 0 3-3V13L23 4Z"/><path d="M23 4v9h9M20 29V19m-4 4 4-4 4 4"/></svg><span class="drop-title">Arraste o arquivo aqui ou clique para escolher</span><span class="drop-file" id="drop-file"></span><input type="file" id="company-file" accept=".json,application/json"></div><details id="no-file"><summary>Não tem esse arquivo?</summary><p class="hint">Envie esta mensagem para a equipe de TI:</p><code class="command" id="it-request">Olá! Preciso do arquivo de configuração do Documenta Works (credencial OAuth do tipo 'App para computador' do Google Cloud, em JSON) para conectar minha conta Google. Pode me enviar?</code><div class="actions"><button class="secondary" id="copy-it-request" type="button">Copiar mensagem</button></div></details></div><div class="actions"><button id="company" type="button">Enviar configuração</button><span class="hint" id="company-state">Ainda não configurado</span></div><div class="inline-error" id="error1" role="alert" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/></svg><span></span></div></div>
<div class="panel" role="tabpanel" id="panel2" aria-labelledby="tab2" hidden><div class="panel-head"><div><p class="eyebrow">Passo 2 de 3</p><h2>Conta Google e ferramenta de IA</h2><div class="step-hint" id="hint2"></div><p>Conecte sua conta Google do trabalho (só leitura) e escolha qual IA deseja usar.</p></div></div><form id="account-form"><div class="config-card"><h3>Ferramenta de IA</h3><p>Você pode trocar de IA a qualquer momento sem precisar informar seu e-mail nem reconectar o Google.</p><div class="field"><label for="assistant" id="assistant-label">Sua ferramenta de IA</label><select id="assistant"><option value="codex">Codex (app da OpenAI)</option><option value="claude-code">Claude Code (app da Anthropic)</option><option value="kiro">Kiro (app da AWS)</option></select><p class="hint" id="assistant-hint">Use a que está instalada no seu computador. Na dúvida, deixe como está.</p><p id="assistant-fixed" hidden>Vamos usar: <strong id="assistant-name"></strong> <button type="button" class="secondary" id="assistant-change">Trocar</button></p></div><div class="actions" id="assistant-save-wrap" hidden><button type="button" id="save-assistant">Aplicar troca de IA</button><span class="hint" id="assistant-save-hint">Mantém sua conta Google e suas pastas salvas.</span></div></div><div class="config-card"><h3>Conta Google</h3><div id="connected-account-box" hidden><span class="connected-pill">&#10003; Conta Google conectada</span><p class="hint">Sua conexão Google está ativa. Só reconecte abaixo se quiser trocar de conta ou renovar a permissão.</p></div><div id="google-email-fields"><div class="field"><label for="email">E-mail da conta Google</label><input id="email" type="email" placeholder="voce@empresa.com.br" required></div><div class="actions"><button id="connect">Conectar com Google</button></div></div></div></form><div class="config-card" id="email-reports-card" hidden><h3>Avisos de erro por e-mail</h3><p>Envie o horário, a versão e o código da falha à equipe de suporte.</p><button type="button" id="email-reports">Autorizar envio pelo Gmail</button></div>
<div class="inline-error" id="error2" role="alert" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/></svg><span></span></div><div class="login-wait" id="login-wait" role="status" hidden><span class="loading-spinner" aria-hidden="true"></span><div><p>Uma página do Google abriu. Escolha sua conta e clique em Permitir. Depois volte para esta tela — ela continua sozinha.</p><a id="google-login" href="https://accounts.google.com/" target="_blank" rel="noopener noreferrer" hidden>A página não abriu? Clique aqui</a></div></div></div>
<div class="panel" role="tabpanel" id="panel3" aria-labelledby="tab3" hidden><div class="panel-head"><div><p class="eyebrow">Passo 3 de 3</p><h2>Pastas do Google Drive</h2><div class="step-hint" id="hint3"></div><p>Marque as pastas que deseja incluir na busca e depois clique em <strong>Aplicar e atualizar busca</strong> na barra inferior.</p><p id="scope-summary" class="hint" hidden>Nenhum escopo selecionado</p></div></div><fieldset><legend class="sr-only">Onde procurar</legend><div class="scopes"><label class="scope"><input type="radio" name="scope" value="specific"><svg class="scope-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/></svg><span><em class="scope-badge">Recomendado</em><strong>Escolher pastas</strong><small>Só as pastas que você marcar abaixo</small></span></label><label class="scope"><input type="radio" name="scope" value="shared"><svg class="scope-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="8" r="3"/><path d="M3 19a6 6 0 0 1 12 0"/><circle cx="17" cy="9" r="2.5"/><path d="M16 14.5a5 5 0 0 1 5 4.5"/></svg><span><strong>Compartilhados comigo</strong><small>Tudo que compartilharam com você</small></span></label><label class="scope"><input type="radio" name="scope" value="root"><svg class="scope-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11 12 4l9 7"/><path d="M5 10v9h5v-5h4v5h5v-9"/></svg><span><strong>Meu Drive</strong><small>Todo o seu Drive pessoal</small></span></label><label class="scope"><input type="radio" name="scope" value="all"><svg class="scope-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/></svg><span><strong>Permitir tudo</strong><small>Seu Drive e os compartilhados. Cada atualização faz uma varredura completa e pode demorar.</small></span></label></div></fieldset><div id="specific"><div class="folder-toolbar"><div><h3>Navegar e marcar pastas</h3><p class="folder-toolbar-sub">Clique em uma pasta para marcar/desmarcar, ou em “Abrir subpastas” para entrar nela.</p></div><button type="button" class="secondary" id="load-shared" title="Recarrega apenas a lista de pastas exibida abaixo">Recarregar lista</button></div><div class="fields"><div class="field"><label for="folder-source">Origem no Drive</label><select id="folder-source"><option value="mine">Meu Drive</option><option value="shared">Compartilhados comigo</option></select></div><div class="field"><label for="folder-search">Filtrar pasta nesta tela</label><input id="folder-search" type="search" placeholder="Digite parte do nome da pasta"></div></div><div id="folder-path" aria-label="Caminho da pasta"></div><p class="folder-counter" id="folder-counter" hidden>Nenhuma pasta selecionada</p><div class="folder-list" id="folders"></div><button class="secondary" id="more-folders" hidden>Carregar mais pastas</button><details id="link-entry"><summary>Adicionar por links ou IDs</summary><label for="root" class="hint link-input-label">Links ou IDs de pastas</label><textarea id="root" rows="3" placeholder="Um link ou ID por linha"></textarea><div class="actions"><button class="secondary" id="add-links">Adicionar à seleção</button></div></details></div><div class="selection-box"><div class="selection-info" id="selection-info"><div class="split"><strong id="selection-count">Nenhuma pasta selecionada</strong><button class="secondary" id="clear-folders" aria-label="Limpar seleção">Limpar<span class="clear-extra"> seleção</span></button></div><div id="selected-folders" class="selection-tags"></div></div><div class="sync-wrap"><button id="sync">Preparar minha busca</button></div></div><div class="inline-error" id="error3" role="alert" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/></svg><span></span></div><div id="progress" hidden aria-live="polite" class="prep-card" data-state="active"><div class="prep-visual" aria-hidden="true"><span class="prep-ring"></span><svg class="prep-logo" viewBox="80 115 1770 1700" aria-hidden="true"><rect x="90" y="445" width="338" height="337" rx="38" fill="#6A38E8"/><path fill="#5BBBEC" d="M1077 163A38 38 0 0 1 1135 130L1678 421C1780 476 1840 580 1840 693V1110C1840 1040 1795 975 1732 941L1118 614C1095 601 1077 575 1077 547Z"/><path fill="#6A38E8" d="M689 913H1039A38 38 0 0 1 1077 951V1273C1077 1305 1112 1325 1135 1307L1728 990C1745 981 1748 957 1732 941C1795 975 1840 1040 1840 1110V1240C1840 1352 1778 1457 1678 1510L1135 1800C1112 1812 1077 1795 1077 1768V1376C1077 1355 1060 1338 1039 1338H689A38 38 0 0 1 651 1300V951A38 38 0 0 1 689 913Z"/></svg></div><h3 class="loading-heading"><span class="loading-spinner" aria-hidden="true"></span>Lendo suas pastas…</h3><p class="hint">Lendo os nomes e as datas dos arquivos das pastas escolhidas. Você pode acompanhar por aqui.</p><p class="hint wait-note prep-note"><svg class="note-ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.5"/></svg><span>Isso pode levar de alguns minutos a mais de uma hora, conforme a quantidade de arquivos. Pode continuar usando o computador; deixe esta janela aberta (pode minimizar).</span></p><progress id="bar" aria-label="Leitura em andamento"></progress><div class="metrics"><span><b id="folder-count">0</b> pastas lidas</span><span><b id="file-count">0</b> arquivos</span><span id="pending">Iniciando</span></div><details class="prep-details"><summary>Ver detalhes</summary><p class="hint" id="current-folder"></p><ul id="recent-folders" class="hint"></ul></details></div></div>

</section>
<section id="support-view" aria-labelledby="support-title" hidden>
<div class="workspace-head"><div><h1 id="support-title" tabindex="-1">Ajuda da TI</h1><p>Verifique a instalação local e a integração com sua ferramenta de IA.</p></div></div>
<details id="diagnostics" open><summary>Integração e verificações do sistema</summary><div class="integration-summary" aria-live="polite"><strong id="presence-name">Integração com sua IA</strong><p id="presence-profile" class="hint"></p><p id="presence-files" class="hint"></p><p id="presence-local" class="hint"></p><p id="presence-host" class="hint">Conexão na sessão da IA ainda não confirmada.</p><p id="presence-guide" class="hint"></p><p id="presence-agent" class="hint"></p><code id="presence-command" class="command"></code><button id="copy-presence" class="secondary" type="button">Copiar comando de verificação</button></div><p class="hint">Use estas ferramentas se precisar diagnosticar ou preparar a integração com a IA.</p><div class="actions"><button id="diagnose">Verificar instalação</button><button class="secondary" id="repair">Preparar minha IA globalmente</button></div><div class="checks" id="checks"></div><details class="technical"><summary>Detalhes técnicos (para a TI)</summary><p class="hint">O arquivo deve ser uma credencial OAuth do tipo Desktop em JSON. Tokens e contas de serviço não são aceitos. A integração usa um servidor MCP via stdio e um agente global instalado no perfil do usuário.</p></details></details>
</section>
<footer>Busca inteligente neste computador · seus arquivos continuam no Drive</footer>
<section class="conn-section" id="conn-section" aria-labelledby="conn-title"><h2 id="conn-title">Sua conexão</h2><div id="conn-slot"></div></section>
</div></main></div>
<dialog class="help-dialog" id="help-dialog" aria-labelledby="help-title"><h2 id="help-title">Precisa de ajuda?</h2><details><summary>Não tenho o arquivo da TI</summary><p>Esse arquivo é enviado pela equipe de TI da sua empresa. No passo 1, abra “Não tem esse arquivo?” e copie a mensagem pronta para enviar à TI.</p></details><details><summary>O Google mostrou um erro</summary><p>Confira se você usou o e-mail do trabalho, o mesmo que digitou no passo 2. Se o erro continuar, peça à equipe de TI para liberar o acesso da sua conta.</p></details><details><summary>Não encontro minha pasta</summary><p>Use a busca por nome no passo 3, veja a opção “Compartilhados comigo” ou cole o link da pasta em “Adicionar por links ou IDs”.</p></details><details><summary>A preparação está demorando</summary><p>É normal: com muitos arquivos, pode levar mais de uma hora. Pode continuar usando o computador. Deixe esta janela aberta (pode minimizar); avisaremos aqui quando terminar. O que já foi preparado fica salvo e é aproveitado se for preciso tentar de novo.</p></details><details><summary>O assistente não achou meu documento</summary><p>Confira se a pasta onde ele está foi selecionada no passo 3. Se não foi, selecione a pasta e prepare a busca de novo.</p></details><details><summary>Como a busca funciona e a privacidade</summary><p>A busca encontra seus documentos pelo nome e também pelo assunto, e sempre mostra o link de onde veio a informação. Depois que você escolhe as pastas, a busca inteligente é preparada neste computador. O texto dos documentos não é guardado: ele é lido de novo no Drive a cada consulta, e o acesso à sua conta é conferido sempre. Suas senhas ficam no cofre do próprio computador.</p><p>Para voltar a esta tela, abra o programa instalado de novo.</p></details><details><summary>Já conectei minha conta antes</summary><p>Conecte de novo no passo 2 para renovar a permissão. O acesso é só para leitura: nada é alterado nos seus arquivos. O Google confere se a conta escolhida é a do e-mail digitado.</p></details><details><summary>Abrir esta tela em outro navegador</summary><p>Copie o link e cole no navegador que preferir, neste mesmo computador.</p><button type="button" class="secondary" id="copy-link">Copiar link desta tela</button></details><details><summary>Links de ajuda</summary><div class="actions"><a href="https://developers.openai.com/codex/mcp/" target="_blank" rel="noopener noreferrer">Ajuda Codex</a><a href="https://code.claude.com/docs/en/mcp" target="_blank" rel="noopener noreferrer">Ajuda Claude</a><a href="https://developers.google.com/workspace/guides/create-credentials" target="_blank" rel="noopener noreferrer">Ajuda para a TI</a></div></details><div class="actions"><button type="button" id="help-close">Fechar</button></div></dialog>
<script nonce="__SESSION__">const $=id=>document.getElementById(id)||document.createElement('div'),session='__SESSION__';
let view=location.hash==='#configuracao'?'settings':null;
let state={},first=true,ended=false,timer=null,currentTab=1,lastRevision=-1,folderItems=[],trail=[],pendingTrail=[],appendPage=false,browseStarted=false,selectionRestored=false,scopeDefaulted=false,closeTimer=null;
const selected=new Map();let chosen='',nextPage=null,selectionKey='',folderKey='',selectionOwner=null,selectionQueue=Promise.resolve(),selectionSaves=0,selectionUnsaved=false;
let lastError='',lastErrorPolled=false,dismissedError='';
function clearInlineErrors(){for(const n of [1,2,3]){const el=$('error'+n),span=el?.querySelector('span');if(!el)continue;el.hidden=true;if(span)span.textContent=''}}
function showInlineError(text){const el=$('error'+currentTab),box=el?.querySelector('span');if(!el||!box)return;if(!el.hidden&&box.textContent===text)return;clearInlineErrors();box.textContent=text;el.hidden=false}
function message(text,error=false,polled=false){const msg=$('message'),box=$('status');if(msg)msg.textContent=text;if(box)box.dataset.error=String(error);if(!error||!text){if(!polled||lastErrorPolled){lastError='';dismissedError='';clearInlineErrors()}return}lastError=text;lastErrorPolled=polled;if(!polled)dismissedError='';if(text!==dismissedError)showInlineError(text)}
function stepMessage(s){if(s.error||s.busy)return s.message;if(!s.oauthReady)return 'Comece escolhendo o arquivo que a TI te enviou.';if(!s.connected)return 'Agora conecte sua conta Google.';return s.message}
const BASE_TITLE=document.title||'Documenta Works';
function fmtN(n){return Number(n||0).toLocaleString('pt-BR')}
function fmtElapsed(secs){const m=Math.floor(secs/60);if(m<1)return 'menos de 1 min';if(m<60)return m+' min';const h=Math.floor(m/60),r=m%60;return h+' h'+(r?' '+r+' min':'')}
function docTotal(p){return p.indexedDocuments!=null&&p.pendingDocuments!=null?p.indexedDocuments+p.pendingDocuments:null}
function updateTitle(s){const p=s.semanticProgress||{},total=docTotal(p);let t=BASE_TITLE;if(p.active)t=(total!=null?'('+fmtN(p.indexedDocuments)+'/'+fmtN(total)+') ':'')+'Preparando \u00b7 Documenta Works';else if(p.phase==='complete')t='\u2713 Pronto \u00b7 Documenta Works';else if(p.phase==='partial'||p.phase==='error')t='Aten\u00e7\u00e3o \u00b7 Documenta Works';else if(s.syncProgress?.active)t='Lendo as pastas \u00b7 Documenta Works';if(document.title!==t)document.title=t}
function renderSemantic(p={}){
 const box=$('semantic-progress');box.hidden=!p.phase;if(!p.phase)return;
 box.setAttribute('aria-busy',String(Boolean(p.active)));
 const phases={starting:'Iniciando o preparo…',downloading_model:'Baixando o modelo local de busca (primeira vez)…',inventory:'Conferindo a lista de arquivos…',refreshing_inventory:'Atualizando a lista de arquivos no Drive…',model:'Carregando a busca inteligente…',pending:'Conferindo os documentos pendentes…',reading:'Lendo e validando um documento…',embedding:'Preparando a busca inteligente no computador…',saved:'Progresso salvo. Avançando…',continuing:'Iniciando o próximo lote automaticamente…',verifying:'Conferindo o acesso e as versões finais…',complete:'Busca inteligente pronta',partial:'Há documentos pendentes',error:'O preparo não foi concluído'};
 const total=docTotal(p),empty=p.phase==='complete'&&total===0;
 $('semantic-title').textContent=p.active?'Preparando a busca nos seus documentos\u2026':p.phase==='complete'?(empty?'Nenhum documento para preparar':'Busca pronta'):p.phase==='partial'?'Continue o preparo':'Preparo interrompido';box.dataset.state=p.active?'active':p.phase==='complete'?'complete':'attention';
 $('semantic-stage').textContent=phases[p.phase]||'Preparando…';$('semantic-spinner').hidden=!p.active;
 $('semantic-documents').hidden=empty;
 $('semantic-documents').textContent=(total!=null?fmtN(p.indexedDocuments)+' de '+fmtN(total)+' documentos preparados':p.processed?fmtN(p.processed)+' documentos preparados at\u00e9 agora':'Contando os documentos\u2026')+(p.failures?' \u00b7 '+fmtN(p.failures)+' com falha':'');
 $('semantic-chunks').textContent=p.chunksTotal>0?fmtN(p.chunksDone)+' de '+fmtN(p.chunksTotal)+' trechos neste documento':'';
 const secs=p.elapsedSeconds||0;$('semantic-time').textContent=(p.active?'Preparando h\u00e1 ':'Dura\u00e7\u00e3o: ')+fmtElapsed(secs);
 const bar=$('semantic-bar');bar.hidden=empty||(!p.active&&p.phase!=='complete');bar.removeAttribute('value');bar.removeAttribute('max');
 if(total>0){bar.max=total;bar.value=p.indexedDocuments}
 if(p.phase==='verifying'&&p.total>0){bar.max=p.total;bar.value=p.verified||0}
 if(p.phase==='complete'){bar.max=1;bar.value=1}
 $('semantic-away').hidden=!p.active;
 $('semantic-detail').textContent=p.phase==='partial'?(p.indexedDocuments>0?'Os documentos prontos j\xe1 podem ser consultados na conversa. Use Atualizar documentos para conferir as altera\xe7\xf5es e as vers\xf5es pendentes. Você pode refazer a coleta completa se necessário.':'O avan\u00e7o est\u00e1 salvo. O preparo parou porque n\u00e3o houve avan\u00e7o suficiente ou atingiu o limite de seguran\u00e7a; abra "Ferramentas para a TI" ou tente novamente.'):p.phase==='complete'?'Voc\u00ea j\u00e1 pode abrir a conversa e perguntar sobre os documentos.':p.phase==='error'?'Confira a mensagem abaixo. O progresso j\u00e1 salvo ser\u00e1 aproveitado na pr\u00f3xima tentativa.':'Os pr\u00f3ximos lotes come\u00e7am automaticamente enquanto houver documentos avan\u00e7ando.';
 const reasonLabels={model_missing:'modelo local de busca ainda não baixado neste computador',model_incompatible:'modelo local incompatível ou corrompido',model_unsafe_path:'pasta do modelo local recusada (link simbólico)',model_tls_error:'erro SSL/TLS ao baixar o modelo em huggingface.co',model_timeout:'tempo esgotado ao baixar o modelo em huggingface.co',model_network_unavailable:'sem conexão com huggingface.co para baixar o modelo',stale_inventory:'inventário desatualizado (atualize os documentos ou refaça a coleta)',stale_document:'arquivo modificado durante a leitura',document_too_large:'acima do limite de tamanho',document_too_complex:'estrutura muito complexa',content_access_denied:'sem permissão de leitura',access_denied:'sem permissão no Drive',insufficient_permissions:'sem permissão de leitura/download no arquivo',drive_api_disabled:'Google Drive API desativada no projeto Google Cloud',token_revoked:'autorização Google revogada ou expirada (reconecte)',authentication_required:'sessão Google expirada (reconecte)',account_mismatch:'conta Google diferente da configurada',domain_policy_blocked:'bloqueado por política do Google Workspace',shared_drive_access_denied:'sem acesso ao Drive Compartilhado',root_unavailable:'pasta raiz inacessível ou na lixeira',changes_baseline_required:'marcador incremental expirado (revarrer pastas)',drive_timeout:'tempo esgotado ao falar com o Google Drive',drive_tls_error:'erro SSL/TLS ao conectar ao Google Drive (proxy/certificado)',network_unavailable:'sem conexão com o Google Drive',google_server_error:'instabilidade temporária nos servidores do Google (5xx)',unexpected_redirect:'redirecionamento inesperado na rede (proxy/portal cativo)',incomplete_search:'listagem incompleta retornada pelo Google Drive',content_authorization_required:'permissão de leitura de conteúdo pendente (reconecte)',not_found:'arquivo indisponível para a conta conectada no Drive',outside_scope:'fora da pasta escolhida ou com múltiplas pastas',ineligible:'arquivo na lixeira ou atalho',rate_limited:'limite temporário da API Google',api_unavailable:'erro ou recurso não suportado pela API Google',pdf_text_unavailable:'PDF baixado, mas sem texto pesquisável extraído',content_unavailable:'falha ao ler ou extrair o conteúdo',invalid_document:'formato interno não reconhecido',tokenization_failed:'texto fora do limite do tokenizador local',embedding_unavailable:'erro ao gerar embeddings locais',access_unverified:'acesso ou validação indisponível no momento',prepare_error:'erro inesperado ao preparar',semantic_index_limit:'limite de trechos do índice'};
 const reasonText=p.failureReasons?Object.entries(p.failureReasons).filter(([,v])=>v>0).map(([k,v])=>(reasonLabels[k]||k)+': '+v).join('; '):'';
 $('semantic-wait').textContent=p.active&&p.secondsSinceUpdate>=45?'Sem novo avanço há '+p.secondsSinceUpdate+' s. A etapa atual pode estar demorando; ainda não há confirmação de conclusão.':p.failures?p.failures+' documento(s) tiveram falha nesta etapa'+(reasonText?' ('+reasonText+').':'.'):'';
}
const STEP_STATES={'Concluído':'done','Conectada':'done','Lista pronta':'done','Preparado':'done','Preparando a busca':'progress','Atualizando':'progress','Busca parcial':'attention','Busca pendente':'attention'};
const HINTS={1:'Escolha o arquivo que a TI te enviou e clique em Enviar configuração.',2:'Digite seu e-mail de trabalho e clique em Conectar com Google. Uma página do Google vai abrir.',3:'Escolha onde procurar e clique em Preparar minha busca.'};
function setHint(n,done){const el=$('hint'+n),key=String(done);if(el.dataset.key===key)return;el.dataset.key=key;el.replaceChildren();if(!done){el.textContent=HINTS[n];return}el.append('Pronto! ');if(n===3){const a=document.createElement('a');a.className='button-primary';a.href='chat/';a.textContent='Ir para a conversa →';el.append(a);return}const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent='Siga para o próximo passo →';b.onclick=()=>showTab(n+1,true);el.append(b)}
const ASSISTANT_NAMES={'claude-code':'Claude Code','codex':'Codex','kiro':'Kiro'};
function pickAssistant(s){const d=s.setupDefaults||{},installed=Object.keys(ASSISTANT_NAMES).filter(k=>s.assistants?.[k]);
 if((s.configured||s.connected)&&ASSISTANT_NAMES[s.savedAssistant])return {key:s.savedAssistant,locked:false};
 if(s.agentContextProvided&&ASSISTANT_NAMES[d.assistant])return {key:d.assistant,locked:true};
 if(installed.length===1)return {key:installed[0],locked:true};
 if(ASSISTANT_NAMES[d.assistant]&&(!installed.length||installed.includes(d.assistant)))return {key:d.assistant,locked:false};
 return {key:installed[0]||$('assistant').value,locked:false}}
function showAssistantChoice(locked){$('assistant-name').textContent=ASSISTANT_NAMES[$('assistant').value]||'';$('assistant-fixed').hidden=!locked;for(const id of ['assistant-label','assistant','assistant-hint'])$(id).hidden=locked}
$('assistant-change').onclick=()=>{showAssistantChoice(false);$('assistant').focus()};
function setStep(n,text){$('state'+n).textContent=text;$('tab'+n).dataset.state=STEP_STATES[text]||'pending'}
function showView(next, focus=false){
 const current=next||(state.configured||state.ready||state.pendingSync||state.semanticProgress?.phase?'home':'settings');
 $('workspace').hidden=current!=='home';$('settings-view').hidden=current!=='settings';$('support-view').hidden=current!=='support';
 $('setup-steps').hidden=current!=='settings';$('nav-home').hidden=!(state.configured||state.ready||state.pendingSync||state.semanticProgress?.phase);
 for(const [id,target] of [['nav-home','home'],['nav-settings','settings'],['presence-button','support']]){
  if(current===target)$(id).setAttribute('aria-current','page');else $(id).removeAttribute('aria-current');
 }
 document.body.dataset.view=current;
 const progress=$("progress"),progressHost=$(current==='home'?'workspace-sync':'panel3');
 if(progress.parentElement!==progressHost)progressHost.append(progress);
 if(focus)$({home:'workspace-title',settings:'settings-title',support:'support-title'}[current]).focus();
}
function navigate(next){view=next;showView(next,true)}
$('nav-home').onclick=()=>navigate('home');
$('nav-settings').onclick=()=>{navigate('settings');showTab(state.connected?3:state.oauthReady?2:1)};
function renderWorkspace(s){
 const p=s.semanticProgress||{},savedDocuments=s.savedSemanticDocuments||0,savedPending=s.savedSemanticPending||0,savedEligible=s.savedSemanticEligible||0;
 const accessReady=Boolean(s.ready||s.localReady);
 const canAsk=accessReady||savedDocuments>0||(p.indexedDocuments??p.processed??0)>0;
 $('saved').hidden=!(s.configured||accessReady||s.pendingSync);
 $('search-summary').textContent=s.pendingSync?'Coleta pendente':savedDocuments>0?(savedPending>0&&!p.phase?fmtN(savedDocuments)+' de '+fmtN(savedEligible||savedDocuments+savedPending)+' documentos preparados':fmtN(savedDocuments)+' documentos preparados'):accessReady?'Documentos do Drive':'Configuração salva';
 $('restore').hidden=!(s.pendingSync||!accessReady);
 $('restore').textContent=s.pendingSync?'Retomar coleta':'Conferir acesso';
 const savedComplete=savedDocuments>0&&savedPending===0&&!p.phase;
 $('prepare-semantic').hidden=Boolean(!accessReady||s.pendingSync||p.active||p.phase==='complete'||savedComplete);
 $('prepare-semantic').textContent=(p.phase==='partial'||p.phase==='error'||(savedDocuments>0&&savedPending>0&&!p.phase))?'Retomar preparo':'Preparar busca';
 $('refresh-inventory').hidden=Boolean(!s.manualInventoryAvailable||s.pendingSync||p.active);
 $('rescan-inventory').hidden=Boolean(!s.manualInventoryAvailable||p.active);
 $('restore').disabled=Boolean(s.busy);
 $('prepare-semantic').disabled=Boolean(s.busy)||!accessReady;
 $('workspace-chat').hidden=!canAsk;
 $('workspace-subtitle').textContent=p.active&&canAsk?'Você já pode conversar sobre os documentos preparados.':s.pendingSync&&savedDocuments>0?'Você já pode conversar sobre os '+fmtN(savedDocuments)+' documentos preparados ou retomar a coleta pendente.':'Consulte os arquivos das pastas conectadas ao Google Drive.';
 const showCards=Boolean(s.configured||s.connected||s.pendingSync);
 $('overview-cards').hidden=!showCards;
 if(showCards){
  const activeAi=s.savedAssistant||$('assistant').value||'codex';
  if(typeof document.querySelectorAll==='function')document.querySelectorAll('#overview-ai-pills .ai-pill').forEach(btn=>{
   const key=btn.dataset.ai;
   btn.setAttribute('aria-pressed',String(key===activeAi));
   btn.dataset.installed=String(Boolean(s.assistants?.[key]));
   btn.disabled=Boolean(s.busy);
  });
  const folderList=Array.isArray(s.selectedFolders)?s.selectedFolders:[];
  const scopeNames={all:'Todo o Google Drive',shared:'Compartilhados comigo',root:'Meu Drive'};
  const chips=$('overview-folder-chips');
  if(typeof chips.replaceChildren==='function')chips.replaceChildren();
  if(folderList.length){
   $('overview-folders-summary').textContent=folderList.length===1?'1 pasta selecionada na busca:':folderList.length+' pastas selecionadas na busca:';
   if(typeof document.createElement==='function'){
    folderList.slice(0,5).forEach(f=>{const chip=document.createElement('span');chip.className='overview-folder-chip';chip.title=f.name;chip.textContent=f.name;chips.append(chip)});
    if(folderList.length>5){const more=document.createElement('span');more.className='overview-folder-chip';more.textContent='+'+(folderList.length-5)+' mais';chips.append(more)}
   }
  }else if(s.savedScope&&scopeNames[s.savedScope]){
   $('overview-folders-summary').textContent='Escopo atual: '+scopeNames[s.savedScope];
  }else{
   $('overview-folders-summary').textContent='Escolha quais pastas do Drive deseja incluir na busca.';
  }
  $('overview-change-folders').disabled=Boolean(s.busy);
 }
 showView(view);
}
function showTab(n,focus=false){currentTab=n;dismissedError=lastError;clearInlineErrors();document.querySelectorAll('[data-tab]').forEach(t=>{const active=Number(t.dataset.tab)===n;t.setAttribute('aria-selected',String(active));t.tabIndex=active?0:-1;$('panel'+t.dataset.tab).hidden=!active;if(active&&focus)t.focus()});if(n===3&&state.connected&&!browseStarted&&!state.busy)browse();}
document.querySelectorAll('[data-tab]').forEach(t=>{t.onclick=()=>showTab(Number(t.dataset.tab));t.onkeydown=e=>{let n=Number(t.dataset.tab);if(e.key==='ArrowRight'||e.key==='ArrowDown')n=n%3+1;else if(e.key==='ArrowLeft'||e.key==='ArrowUp')n=(n+1)%3+1;else if(e.key==='Home')n=1;else if(e.key==='End')n=3;else return;e.preventDefault();showTab(n,true)}});
async function action(name,data={}){if(ended)return false;lastError='';clearInlineErrors();try{const r=await fetch('./'+name,{method:'POST',headers:{'Content-Type':'application/json','X-Documenta-Session':session},body:JSON.stringify(data)});if(!r.ok)throw Error();if(name==='close'){ended=true;clearInterval(timer);message('Configuração encerrada. Você pode fechar esta página.');document.querySelectorAll('button,input,select,textarea').forEach(e=>e.disabled=true);return true}await refresh();return true}catch{message('Não deu certo agora. Aguarde alguns segundos e tente de novo; se continuar, feche e abra de novo o programa instalado.',true);return false}}
function persistSelection(){if(!state.connected){message('Conecte sua conta Google no passo 2 antes de escolher as pastas.',true);return}const folders=[...selected.values()].map(x=>({value:x.value,name:x.name})),owner=state.selectionOwner;selectionSaves++;selectionUnsaved=true;$('sync').disabled=true;message('Salvando seleção neste computador...');selectionQueue=selectionQueue.then(async()=>{try{const r=await fetch('./selection',{method:'POST',headers:{'Content-Type':'application/json','X-Documenta-Session':session},body:JSON.stringify({folders,owner}),keepalive:true});const data=await r.json();if(!r.ok||!data.saved)throw Error();if(selectionSaves===1){selectionUnsaved=false;message('Seleção salva neste computador. O acesso será conferido ao preparar a busca.')}}catch{message('Não conseguimos salvar suas pastas. Marque ou desmarque uma pasta para tentar de novo antes de fechar.',true)}finally{selectionSaves--;$('sync').disabled=!!state.busy||!state.connected||selectionSaves>0||selectionUnsaved}})}
window.addEventListener('beforeunload',e=>{if(selectionSaves||selectionUnsaved){e.preventDefault();e.returnValue=''}});
function scope(value,label){chosen=value;document.querySelectorAll('[name=scope]').forEach(x=>x.checked=x.value===value);$('specific').hidden=value!=='specific';$('selection-info').hidden=value!=='specific';$('scope-summary').textContent=label||'';if(value==='specific'){selection();if(state.connected&&!browseStarted&&!state.busy)browse()}}
document.querySelectorAll('[name=scope]').forEach(x=>x.onchange=()=>scope(x.value,x.closest('label').querySelector('strong').textContent));
function selection(){const key=JSON.stringify([[...selected],chosen,!!state.busy]);if(key===selectionKey)return;selectionKey=key;const activeTag=document.activeElement?.closest('.selection-tag');const activeId=activeTag?.dataset.selectionId;const n=selected.size;const countText=n?n+' pasta'+(n===1?' selecionada':'s selecionadas'):'Nenhuma pasta selecionada';$('selection-count').textContent=countText;document.querySelector('.selection-box').classList.toggle('has-selection',n>0&&chosen==='specific');$('folder-counter').textContent=countText;$('selected-folders').replaceChildren();for(const [id,item] of selected){const b=document.createElement('button');b.className='selection-tag';b.dataset.selectionId=id;b.textContent=item.name+' ×';b.setAttribute('aria-label','Remover '+item.name);b.disabled=!!state.busy;b.onclick=()=>{selected.delete(id);selection();renderFolders();persistSelection()};$('selected-folders').append(b)}if(chosen==='specific')$('scope-summary').textContent=n?n+' pasta(s) selecionada(s)':'Nenhuma pasta selecionada';if(activeId){const target=[...$('selected-folders').children].find(e=>e.dataset.selectionId===activeId);(target||$('clear-folders')).focus()}}
function linkCard(){const card=document.createElement('button');card.className='folder-tile link-tile';card.type='button';card.setAttribute('aria-controls','link-entry');card.setAttribute('aria-expanded',String($('link-entry').open));card.disabled=!!state.busy;const symbol=document.createElement('span');symbol.className='link-symbol';symbol.setAttribute('aria-hidden','true');symbol.textContent='+';const title=document.createElement('strong');title.textContent='Adicionar por links ou IDs';const hint=document.createElement('small');hint.textContent='Um ou vários, um por linha';card.append(symbol,title,hint);card.onclick=()=>{$('link-entry').open=!$('link-entry').open;if($('link-entry').open)$('root').focus()};return card}
$('link-entry').addEventListener('toggle',()=>{const c=document.querySelector('.link-tile');if(c)c.setAttribute('aria-expanded',String($('link-entry').open))});
function folderIcon(){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 48 40');svg.setAttribute('fill','none');svg.setAttribute('aria-hidden','true');const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d','M4 11a4 4 0 0 1 4-4h11l5 5h16a4 4 0 0 1 4 4v17a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V11Z');p.setAttribute('fill','currentColor');p.setAttribute('fill-opacity','.28');p.setAttribute('stroke','currentColor');p.setAttribute('stroke-width','1.5');svg.append(p);return svg}
function renderFolders(){const key=JSON.stringify([folderItems,[...selected.keys()],trail,nextPage,$('folder-source').value,$('folder-search').value,!!state.busy,!!state.connected]);if(key===folderKey)return;folderKey=key;const container=$('folders');const focused=container.contains(document.activeElement)?document.activeElement:null;const focusId=focused?.dataset.folderId,focusClass=focused?.className;container.replaceChildren();const query=$('folder-search').value.trim().toLocaleLowerCase();const items=folderItems.filter(f=>f.name.toLocaleLowerCase().includes(query));if(!items.length){const empty=document.createElement('p');empty.className='hint empty-folders';empty.textContent=!state.connected?'Conecte sua conta no passo 2 para ver as pastas.':query?'Nenhuma pasta nesta página corresponde ao nome. Carregue mais pastas ou navegue.':'Nenhuma pasta carregada aqui. Clique em Recarregar lista ou adicione um link.';container.append(empty)}for(const f of items){const row=document.createElement('div');row.className='folder-tile';row.dataset.selected=String(selected.has(f.id));const pick=document.createElement('button');pick.type='button';pick.className='folder-pick';pick.dataset.folderId=f.id;pick.disabled=!!state.busy||!state.connected;pick.setAttribute('aria-pressed',String(selected.has(f.id)));pick.setAttribute('aria-label','Selecionar pasta '+f.name);const title=document.createElement('strong');title.textContent=f.name;const mark=document.createElement('span');mark.className='folder-mark';mark.setAttribute('aria-hidden','true');mark.textContent=selected.has(f.id)?'✓ Selecionada':'Selecionar';pick.append(folderIcon(),title,mark);pick.onclick=()=>{if(selected.has(f.id))selected.delete(f.id);else{if(selected.size>=100){message('Você pode escolher até 100 pastas. Desmarque algumas para continuar.',true);return}selected.set(f.id,{name:f.name,value:f.id})}scope('specific');selection();renderFolders();persistSelection()};const open=document.createElement('button');open.className='folder-open';open.dataset.folderId=f.id;open.textContent='Abrir subpastas →';open.setAttribute('aria-label','Ver pastas dentro de '+f.name);open.disabled=!!state.busy||!state.connected;open.onclick=()=>browse([...trail,f]);row.append(pick,open);container.append(row)}container.append(linkCard());$('more-folders').hidden=!nextPage;$('more-folders').disabled=!!state.busy;renderPath();if(focused){const target=[...container.querySelectorAll('button')].find(e=>e.className===focusClass&&e.dataset.folderId===focusId);if(target)target.focus()}}
function renderPath(){$('folder-path').replaceChildren();const home=document.createElement('button');home.type='button';home.className='secondary';home.textContent=$('folder-source').value==='mine'?'Meu Drive':'Compartilhados comigo';home.disabled=!!state.busy||!state.connected;home.onclick=()=>browse([]);$('folder-path').append(home);trail.forEach((f,i)=>{const sep=document.createElement('span');sep.className='crumb-sep';sep.setAttribute('aria-hidden','true');sep.textContent='›';const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent=f.name;b.disabled=!!state.busy;b.onclick=()=>browse(trail.slice(0,i+1));$('folder-path').append(sep,b)})}
async function browse(path=trail,more=false){if(document.body.dataset.view!=='settings'||!state.connected||state.busy)return;browseStarted=true;pendingTrail=path.slice();appendPage=more;const accepted=await action('browse',{parent:path.length?path[path.length-1].id:'root',source:$('folder-source').value,pageToken:more?nextPage:null});if(!accepted)browseStarted=false}
$('load-shared').onclick=()=>browse();$('more-folders').onclick=()=>browse(trail,true);$('folder-source').onchange=()=>{browseStarted=false;folderItems=[];nextPage=null;trail=[];$('folder-search').value='';renderFolders();browse([])};$('folder-search').oninput=renderFolders;
$('clear-folders').onclick=()=>{selected.clear();selection();renderFolders();persistSelection()};
function parseLink(value){const original=value.trim();if(/^[A-Za-z0-9_-]{1,200}$/.test(original)&&!['root','all_drive','all_shared'].includes(original)&&!original.startsWith('selection-'))return {id:original,name:'Pasta por ID · '+original,value:original};let u;try{u=new URL(original)}catch{throw Error()}if(u.protocol!=='https:'||u.hostname!=='drive.google.com'||u.username||u.password)throw Error();const match=u.pathname.match(/\/folders\/([A-Za-z0-9_-]{1,200})(?:\/|$)/);if(!match||match[1].startsWith('selection-')||['root','all_drive','all_shared'].includes(match[1]))throw Error();return {id:match[1],name:'Pasta por link · '+match[1],value:original}}
$('add-links').onclick=()=>{try{const lines=$('root').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);if(!lines.length||lines.length>100)throw Error();const parsed=lines.map(parseLink);if(new Set([...selected.keys(),...parsed.map(x=>x.id)]).size>100)throw Error();for(const item of parsed)selected.set(item.id,item);$('root').value='';scope('specific');selection();renderFolders();persistSelection()}catch{message('Esse link não parece ser de uma pasta do Google Drive. Copie o link da pasta no Drive e cole um por linha (até 100).',true)}};
const NO_FILE='Escolha primeiro o arquivo que a TI te enviou (clique na área tracejada).';
const NOT_CONFIG="Esse arquivo não é o de configuração. Peça à TI o arquivo correto (veja 'Não tem esse arquivo?').";
const dropZone=$('drop-zone'),fileInput=$('company-file');
function showFileName(){const f=fileInput.files[0];$('drop-file').textContent=f?f.name:''}
fileInput.onchange=showFileName;
['dragenter','dragover'].forEach(t=>dropZone.addEventListener(t,e=>{e.preventDefault();dropZone.dataset.drag='true'}));
dropZone.addEventListener('dragleave',()=>{dropZone.dataset.drag='false'});
dropZone.addEventListener('drop',e=>{e.preventDefault();dropZone.dataset.drag='false';const files=e.dataTransfer.files;if(fileInput.disabled||!files.length)return;if(!/\.json$/i.test(files[0].name)){message(NOT_CONFIG,true);return}fileInput.files=files;showFileName()});
$('company').onclick=async()=>{const file=$('company-file').files[0];if(!file){message(NO_FILE,true);return}try{if(file.size>65536)throw Error();await action('configure',{config:JSON.parse((await file.text()).replace(/^\uFEFF/,''))})}catch{message(NOT_CONFIG,true)}};
$('email-reports').onclick=()=>action('email-reports',{enabled:!state.emailReportsEnabled});
$('account-form').onsubmit=e=>{e.preventDefault();if(selectionSaves||selectionUnsaved){message('Aguarde um instante: suas pastas ainda estão sendo salvas. Depois tente trocar de conta de novo.',true);return}selectionRestored=false;selectionOwner=null;browseStarted=false;folderItems=[];selected.clear();selection();action('connect',{email:$('email').value.trim(),assistant:$('assistant').value})};
$('sync').onclick=()=>{if(selectionSaves||selectionUnsaved){message('Aguarde um instante: suas pastas ainda estão sendo salvas. Depois clique em Preparar minha busca.',true);return}if(!chosen){message('Escolha as pastas ou um escopo antes de continuar.',true);return}if(chosen==='specific'&&!selected.size){message('Selecione pelo menos uma pasta ou adicione links à seleção.',true);return}const root=chosen==='specific'?[...selected.values()].map(x=>x.value):{root:'root',shared:'all_shared',all:'all_drive'}[chosen];view=null;action('sync',{root,assistant:$('assistant').value})};
$('prepare-semantic').onclick=()=>action('index');$('restore').onclick=()=>action('restore');$('refresh-inventory').onclick=()=>action('sync',{root:'',assistant:$('assistant').value});$('rescan-inventory').onclick=()=>action('sync',{root:'',assistant:$('assistant').value,full:true});$('back-folders').onclick=()=>{navigate('settings');showTab(3,true)};$('overview-change-folders').onclick=()=>{navigate('settings');showTab(3,true)};
async function switchAssistant(nextAi){if(!nextAi||state.busy)return;$('assistant').value=nextAi;showAssistantChoice(false);await action('assistant',{assistant:nextAi});renderPresence()}
$('save-assistant').onclick=()=>switchAssistant($('assistant').value);
document.querySelectorAll('#overview-ai-pills .ai-pill').forEach(btn=>{btn.onclick=()=>switchAssistant(btn.dataset.ai)});
$('diagnose').onclick=()=>action('diagnose',{assistant:$('assistant').value});$('repair').onclick=()=>action('repair',{assistant:$('assistant').value});function resetClose(){clearTimeout(closeTimer);closeTimer=null;$('close').textContent='Fechar aplicativo';delete $('close').dataset.confirm}
$('close').onclick=()=>{if(selectionSaves||selectionUnsaved){message('Aguarde um instante: suas pastas ainda estão sendo salvas. Se der erro, marque ou desmarque uma pasta para tentar de novo antes de fechar.',true);return}if(!closeTimer){$('close').textContent='Clique de novo para fechar';$('close').dataset.confirm='true';closeTimer=setTimeout(resetClose,4000);return}resetClose();action('close')};
async function copy(text){try{await navigator.clipboard.writeText(text);message('Texto copiado.')}catch{message('Selecione o texto e use Ctrl+C para copiar.')}}
$('copy-link').onclick=()=>copy(location.href);$('copy-it-request').onclick=()=>copy($('it-request').textContent);$('copy-command').onclick=()=>copy($('command').textContent);
async function refresh(){if(ended)return;try{const r=await fetch('./status');if(!r.ok)throw Error();const s=await r.json();if(ended)return;const wasConnected=state.connected,hadOAuth=state.oauthReady;state=s;renderWorkspace(s);renderSemantic(s.semanticProgress);$('email-reports-card').hidden=!s.configured;$('email-reports').disabled=!!s.busy;$('email-reports').textContent=s.emailReportsEnabled?'Desativar avisos por e-mail':'Autorizar envio pelo Gmail';updateTitle(s);if(!first&&!hadOAuth&&s.oauthReady&&currentTab===1)showTab(2);$('runtime-version').textContent='Documenta Works '+s.appVersion;$('connection').textContent=s.connected?'Conta Google conectada':'Google não conectado';$('connection').dataset.state=s.connected?'ok':'off';setStep(1,s.oauthReady?'Concluído':'Pendente');setStep(2,s.connected?'Conectada':'Pendente');setStep(3,s.semanticProgress?.active?'Preparando a busca':s.semanticProgress?.phase==='complete'?'Preparado':s.semanticProgress?.phase==='partial'?'Busca parcial':s.semanticProgress?.phase==='error'?'Busca pendente':s.syncProgress?.active?'Atualizando':(s.savedSemanticDocuments>0&&s.savedSemanticPending===0)?'Preparado':(s.savedSemanticDocuments>0&&s.savedSemanticPending>0)?'Busca parcial':(s.ready||s.localReady)?'Lista pronta':'Pendente');setHint(1,Boolean(s.oauthReady));setHint(2,Boolean(s.connected));setHint(3,Boolean(s.ready||s.localReady));$('company-state').textContent=s.oauthReady?'Configuração da empresa encontrada':'Escolha o arquivo que a TI enviou';$('company-file').hidden=s.oauthReady;$('drop-zone').hidden=s.oauthReady;$('no-file').hidden=s.oauthReady;$('company').hidden=s.oauthReady;const fileLabel=document.querySelector('label[for="company-file"]');if(fileLabel)fileLabel.hidden=s.oauthReady;$('ready').hidden=!s.ready;$('nav-chat').dataset.ready=String(Boolean(s.ready||s.localReady||s.savedSemanticDocuments>0));$('nav-badge').textContent=(s.ready||s.localReady||s.savedSemanticDocuments>0)?'':'Prepare a busca';$('command').textContent=s.command||'';$('copy-command').textContent=s.launchMode==='desktop'?'Copiar instrução':'Copiar comando';$('ready-text').textContent=s.launchMode==='desktop'?'Abra seu projeto no aplicativo Codex e peça para usar o documenta-works.':'Abra sua IA em qualquer projeto e peça para usar o documenta-works.';$('status').dataset.busy=String(s.busy);message(stepMessage(s),s.error,true);for(const id of ['company','company-file','assistant','email','root','add-links','clear-folders','diagnose','repair','restore','close'])$(id).disabled=s.busy;for(const id of ['sync','load-shared','folder-source'])$(id).disabled=s.busy||!s.connected||(id==='sync'&&(selectionSaves>0||selectionUnsaved));$('add-links').disabled=s.busy||!s.connected;$('clear-folders').disabled=s.busy||!s.connected;$('connect').disabled=s.busy||!s.oauthReady;$('connect').textContent=s.connected?'Trocar conta / reconectar Google':'Conectar com Google';$('connected-account-box').hidden=!s.connected;$('assistant-save-wrap').hidden=!(s.connected||s.configured);$('save-assistant').disabled=s.busy;$('sync').textContent=(s.configured||s.ready||s.localReady)?'Aplicar e atualizar busca':'Preparar minha busca';$('refresh-inventory').disabled=s.busy||!s.connected||!s.reuseRoot||s.pendingSync;$('rescan-inventory').disabled=s.busy||!s.connected||!s.reuseRoot;$('prepare-semantic').disabled=s.busy||!(s.ready||s.localReady);document.querySelectorAll('[name=scope]').forEach(x=>x.disabled=s.busy);const link=$('google-login');link.hidden=true;if(s.oauthUrl){try{const u=new URL(s.oauthUrl);if(u.protocol==='https:'&&u.hostname==='accounts.google.com'){link.href=s.oauthUrl;link.hidden=false}}catch{link.hidden=true}}$('login-wait').hidden=link.hidden;const collection=s.lastCollection||{};const date=Date.parse(collection.collectedAt);$('saved-info').textContent=s.pendingSync?'Itens concluídos foram salvos. A retomada confere seu acesso e continua as pendências.':(Number.isNaN(date)?'':'Última atualização: '+new Date(date).toLocaleString('pt-BR')+' · ')+(collection.accessChecked?'Acesso conferido nesta sessão.':'Acesso ainda não conferido nesta sessão.');$('checks').replaceChildren(...(s.diagnosticChecks||[]).map(c=>{const d=document.createElement('div');d.className='check '+(c.ok?'is-ok':'is-warn');d.textContent=(c.ok?'✓ Verificado · ':'! Requer atenção · ')+c.label;const small=document.createElement('small');small.textContent=c.message;d.append(small);return d}));const progress=s.syncProgress||{};$('progress').hidden=!progress.active;if(progress.active){$('folder-count').textContent=progress.folders||0;$('file-count').textContent=progress.files||0;$('pending').textContent=(progress.pending||0)+' pastas pendentes';$('current-folder').textContent='Lendo: '+(progress.currentFolder||'iniciando');$('recent-folders').replaceChildren(...(progress.recentFolders||[]).map(name=>{const li=document.createElement('li');li.textContent=name;return li}));if(currentTab!==3)showTab(3)}if(!selectionSaves&&!selectionUnsaved&&(!selectionRestored||selectionOwner!==(s.selectionOwner||''))){selected.clear();for(const f of s.selectedFolders||[])selected.set(f.id,{name:f.name,value:f.value||f.id});selectionOwner=s.selectionOwner||'';selectionRestored=true;if(selected.size){chosen='specific';scope('specific')}else if(s.savedScope&&s.savedScope!=='specific'){const labels={all:'Permitir tudo',shared:'Compartilhados comigo',root:'Meu Drive'};scope(s.savedScope,labels[s.savedScope]||'')}selection();renderFolders()}const browser=s.folderBrowser||{};if(browser.revision&&browser.revision!==lastRevision){lastRevision=browser.revision;trail=pendingTrail.slice();folderItems=appendPage?[...new Map([...folderItems,...browser.folders].map(f=>[f.id,f])).values()]:browser.folders||[];nextPage=browser.nextPageToken||null;appendPage=false;}$('folder-search').disabled=s.busy;selection();renderFolders();if(first){const defaults=s.setupDefaults||{};$('context-notice').hidden=!s.agentContextProvided;if(defaults.expectedEmail)$('email').value=defaults.expectedEmail;const pick=pickAssistant(s);$('assistant').value=pick.key;showAssistantChoice(pick.locked);if(defaults.driveRoot){try{const item=parseLink(defaults.driveRoot);selected.set(item.id,item);scope('specific')}catch{}}first=false;}if(s.connected&&!chosen&&!scopeDefaulted){scopeDefaulted=true;const labels={all:'Permitir tudo',shared:'Compartilhados comigo',root:'Meu Drive'};scope(s.savedScope||'specific',labels[s.savedScope]||'')}renderPresence();if(s.connected&&!wasConnected&&currentTab===2){showTab(3)}if(s.connected&&currentTab===3&&!browseStarted&&!s.busy)browse();if(selectionUnsaved&&!selectionSaves)message("Há pastas ainda não salvas. Faça uma nova alteração para tentar novamente antes de fechar.",true);}catch{if(!ended)message('Esta tela perdeu a conexão. Feche e abra de novo o programa instalado.',true)}}

const helpDialog=$('help-dialog');
const themeButton=$('theme-toggle');
function applyTheme(theme){document.documentElement.setAttribute('data-theme',theme);const light=theme==='light';themeButton.setAttribute('aria-label',light?'Usar tema escuro':'Usar tema claro');themeButton.setAttribute('aria-pressed',String(light));$('theme-label').textContent=light?'Tema escuro':'Tema claro'}
themeButton.onclick=()=>{const next=document.documentElement.getAttribute('data-theme')==='light'?'dark':'light';applyTheme(next);try{localStorage.setItem('dw-theme',next)}catch(e){document.documentElement.dataset.themeUnsaved='true'}};
applyTheme(document.documentElement.getAttribute('data-theme')==='light'?'light':'dark');
$('help-btn').onclick=()=>{if(typeof helpDialog.showModal==='function')helpDialog.showModal();else helpDialog.setAttribute('open','')};
$('help-close').onclick=()=>{if(typeof helpDialog.close==='function')helpDialog.close();else helpDialog.removeAttribute('open')};
helpDialog.addEventListener('click',e=>{if(e.target===helpDialog)helpDialog.close()});
function renderPresence(){const selectedAssistant=$("assistant").value;const presence=state.integrationPresence?.[selectedAssistant];if(!presence)return;const local=presence.localMcpStatus;$("presence-button").dataset.proof=local;$("presence-button").setAttribute("aria-label","Abrir ferramentas para a TI ("+presence.name+")");$("presence-name").textContent=presence.name+" · Documenta Works";$("presence-profile").textContent="Ambiente: "+(state.runtimeEnvironment||"não identificado")+" · Perfil: "+(presence.profileRoot||"não identificado");$("presence-files").textContent="Agente: "+(presence.agentFileVerified?"arquivo próprio verificado":"arquivo próprio não verificado")+". Integração MCP: "+(presence.installed?"configuração própria verificada.":"não verificada neste perfil.");const when=presence.localMcpCheckedAt?" ("+new Date(presence.localMcpCheckedAt*1000).toLocaleTimeString("pt-BR")+")":"";$("presence-local").textContent="Último teste stdio local: "+(local==="ok"?"três ferramentas de leitura verificadas":local==="failed"?"falhou; execute Verificar instalação novamente":"ainda não executado nesta tela")+when+".";$("presence-guide").textContent=presence.hostInstructions;$("presence-agent").textContent=presence.agentHint;$("presence-command").textContent=presence.verifyCommand||"";$("presence-command").hidden=!presence.verifyCommand;$("copy-presence").hidden=!presence.verifyCommand;}
$('presence-button').onclick=()=>{navigate('support');$('diagnostics').open=true};
$("copy-presence").onclick=()=>copy($("presence-command").textContent);
$("assistant").addEventListener("change",()=>{$("checks").replaceChildren();renderPresence()});
setHint(1,false);setHint(2,false);setHint(3,false);renderFolders();refresh();timer=setInterval(refresh,1200);
const connQuery=window.matchMedia('(max-width:1099px)');
function placeConnection(){const box=$('side-conn'),slot=$('conn-slot'),foot=$('side-foot');if(connQuery.matches){if(box.parentNode!==slot)slot.appendChild(box)}else if(box.parentNode!==foot)foot.prepend(box)}
connQuery.addEventListener('change',placeConnection);placeConnection();
</script></body></html>"""
