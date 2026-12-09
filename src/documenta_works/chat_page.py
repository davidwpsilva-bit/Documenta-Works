"""Self-contained, ephemeral assistant chat; all dynamic content is plain text."""

PAGE = r'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%201932%201932%22%3E%3Cg%20transform%3D%22translate%28966%20966%29%20scale%28.82%29%20translate%28-965%20-965%29%22%3E%3Crect%20x%3D%2290%22%20y%3D%22445%22%20width%3D%22338%22%20height%3D%22337%22%20rx%3D%2238%22%20fill%3D%22%236A38E8%22%2F%3E%3Cpath%20fill%3D%22%235BBBEC%22%20d%3D%22M1077%20163A38%2038%200%200%201%201135%20130L1678%20421C1780%20476%201840%20580%201840%20693V1110C1840%201040%201795%20975%201732%20941L1118%20614C1095%20601%201077%20575%201077%20547Z%22%2F%3E%3Cpath%20fill%3D%22%236A38E8%22%20d%3D%22M689%20913H1039A38%2038%200%200%201%201077%20951V1273C1077%201305%201112%201325%201135%201307L1728%20990C1745%20981%201748%20957%201732%20941C1795%20975%201840%201040%201840%201110V1240C1840%201352%201778%201457%201678%201510L1135%201800C1112%201812%201077%201795%201077%201768V1376C1077%201355%201060%201338%201039%201338H689A38%2038%200%200%201%20651%201300V951A38%2038%200%200%201%20689%20913Z%22%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"><title>Conversa · Documenta Works</title>
<style nonce="__SESSION__">
:root{font-family:'Segoe UI',system-ui,sans-serif;color:#fff;background:#1b053e;color-scheme:dark;--rail-w:264px;--col:760px;--muted:#efe4fb;--accent:#e6d2ff;--line:#ffffff30;--glass:#2a1450;--glass-strong:#2a1450;--text-main:#fff;--surface:#2a1450;--surface-hover:#35195f;--line-strong:#8a7aa8;--edge:none}
*{box-sizing:border-box}
body{margin:0;height:100vh;height:100dvh;overflow:hidden;background:radial-gradient(ellipse at 12% 8%,#b6c6ef1f,transparent 34%),radial-gradient(ellipse at 76% 28%,#af7de31f,transparent 32%),radial-gradient(ellipse at 95% 78%,#ecd6a617,transparent 28%),linear-gradient(135deg,#221040,#180731 65%,#301249);background-attachment:fixed}
button,textarea{font:inherit}button,a,textarea{outline-offset:4px}button:focus-visible,a:focus-visible,textarea:focus-visible,[tabindex]:focus-visible{outline:3px solid #f4db99}
button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:10px 18px;border:1px solid transparent;border-radius:12px;background:var(--accent);color:#260d44;font-weight:600;cursor:pointer;box-shadow:inset 0 1px 0 #ffffff8c,0 5px 14px -7px #08001480;transition:background .16s,box-shadow .2s,transform .2s}
button:hover{background:#f3e9ff}button:disabled{opacity:.48;cursor:not-allowed}button svg{width:18px;height:18px;flex:none;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.secondary{background:var(--surface);border-color:var(--line-strong);color:#fff}.secondary:hover{background:var(--surface-hover)}
a{color:var(--accent);text-underline-offset:4px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
::selection{background:#e6d2ff;color:#260d44}[hidden]{display:none!important}
.app{display:grid;grid-template-columns:var(--rail-w) minmax(0,1fr) 320px;height:100vh;height:100dvh}
.rail,.panel{display:flex;flex-direction:column;gap:18px;padding:24px 18px;min-height:0}.rail{background:linear-gradient(160deg,#ffffff14,#c9a8f50a 50%,#ffffff05);box-shadow:inset 0 1px 0 #ffffff40;backdrop-filter:blur(22px);-webkit-backdrop-filter:blur(22px)}.panel{background:#220e47}
.rail{border-right:1px solid #ffffff22;padding:24px;gap:0}.panel{border-left:1px solid #ffffff33;overflow-y:auto;scrollbar-color:#9f7cbd #28113f}
.brand{display:flex;align-items:center;gap:12px;font-size:17px;font-weight:700;letter-spacing:-.02em;line-height:1.2;white-space:nowrap}.brand-mark{display:grid;place-items:center;flex:none;width:36px;height:36px}.brand-mark svg{width:100%;height:100%;filter:drop-shadow(0 0 1px rgba(255,255,255,.55)) drop-shadow(0 2px 6px rgba(106,56,232,.45))}
.provider{align-self:flex-start;margin-top:14px;font-size:14px;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:4px 12px;background:#ffffff0d}
.rail-actions{display:flex;flex-direction:column;gap:8px}.rail-actions #clear,.rail-actions #save-chat{width:100%;background:var(--surface);border-color:var(--line-strong);box-shadow:none}.rail-actions #clear:hover,.rail-actions #save-chat:hover{background:var(--surface-hover)}.rail-actions #save-chat.saved-ok{border-color:#8fd9a880;color:#d6f5e0}
.saved-section{display:flex;flex-direction:column;gap:8px;margin-top:16px;min-height:0;flex:1;overflow-y:auto;scrollbar-color:#9f7cbd #28113f}
.saved-heading{margin:0;padding:0 4px;font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
.saved-list{display:flex;flex-direction:column;gap:4px}
.saved-row{display:flex;align-items:center;gap:4px;min-width:0}
.saved-open{flex:1;min-width:0;min-height:38px;padding:6px 10px;border:1px solid transparent;border-radius:10px;justify-content:flex-start;text-align:left;background:transparent;color:var(--text-main);box-shadow:none;font-size:13px;font-weight:500}
.saved-open:hover{background:#ffffff14}
.saved-open[aria-current=true]{background:#3a1f68;border-color:#ffffff44;font-weight:600}
.saved-title{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0}
.saved-del{flex:none;width:30px;height:30px;min-height:30px;padding:0;border-radius:8px;background:transparent;border-color:transparent;color:var(--muted);box-shadow:none;font-size:16px;line-height:1}
.saved-del:hover{background:#ff8f7a26;color:#ffe0d8}
/* Navegação principal (igual em chat e setup) */
.app-nav{display:flex;flex-direction:column;gap:6px;margin-top:24px}
.app-nav .nav-item{position:relative;display:flex;align-items:center;gap:12px;min-height:48px;padding:10px 14px;border:1px solid transparent;border-radius:14px;color:#fff;font-size:15px;font-weight:500;line-height:1.2;text-decoration:none;transition:background .16s,border-color .16s}
.app-nav .nav-item:hover{background:#ffffff14}
.app-nav svg{width:20px;height:20px;flex:none;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.app-nav .nav-label{flex:1;min-width:0}
.app-nav .nav-item[aria-current=page]{background:#3a1f68;border-color:#ffffff55;box-shadow:none;font-weight:600}
.app-nav .nav-item[aria-current=page]:before{content:"";position:absolute;left:5px;top:12px;bottom:12px;width:4px;border-radius:4px;background:var(--accent)}
.nav-badge{flex:none;font-size:14px;font-weight:500;padding:3px 9px;border:1px solid #ffcf8a66;border-radius:999px;background:#ffcf8a1f;color:#ffcf8a}
.nav-badge:empty{display:none}
.nav-dot{display:none;flex:none;width:9px;height:9px;border-radius:50%;background:#bbefce;box-shadow:0 0 0 3px #bbefce33}
.app-nav .nav-item[data-ready=true] .nav-dot{display:block}
.app-nav .nav-item[data-ready=true] .nav-badge{display:none}
.side-sep{height:1px;margin:14px 0;border:0;background:#ffffff28}
.button-primary{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:14px 26px;border-radius:14px;background:#e6d2ff;color:#260d44;font-size:16px;font-weight:700;text-decoration:none;box-shadow:inset 0 1px 0 #ffffff8c,0 8px 20px -10px #080014b3;transition:background .16s}
.button-primary:hover{background:#f3e9ff}
.notice{margin:10px 0 0;padding:0 21px;font-size:14px;line-height:1.5;color:var(--muted)}
.chat{display:flex;flex-direction:column;min-width:0;min-height:0;position:relative}
.conversation{overflow-y:auto;overscroll-behavior:contain;scrollbar-color:#9f7cbd #28113f;scrollbar-gutter:stable both-edges;flex:1;min-height:0;padding:32px 28px 20px;overflow-anchor:none}
.empty{min-height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;max-width:var(--col);margin:auto;padding:24px 0 40px}
.empty h1{font-size:clamp(30px,4.4vw,46px);font-weight:500;line-height:1.15;letter-spacing:-.035em;margin:0 auto 40px;max-width:min(100%,22ch);text-wrap:balance}.empty p{color:var(--muted);line-height:1.65;max-width:50ch;margin:0 0 32px}
.empty-setup{display:flex;flex-direction:column;align-items:center;gap:14px;margin:-16px 0 32px}.empty-setup p{margin:0}
.suggestions{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;width:100%}
.suggestions button{min-height:44px;padding:8px 16px;border-radius:999px;font-size:14px;font-weight:400;line-height:1.4;color:#fff;background:var(--surface);border-color:var(--line-strong);box-shadow:none}
.suggestions button:hover{background:var(--surface-hover)}
#messages{max-width:var(--col);margin:0 auto}
.message{margin:0 0 30px;overflow-wrap:anywhere;position:relative}
.message h2{margin:0 0 6px;font-size:14px;font-weight:600;line-height:1.4;color:var(--muted)}
.message.user{margin-left:auto;width:fit-content;max-width:82%;padding:14px 20px;border-radius:22px 22px 6px 22px;background:#36195f;border:1px solid transparent}
.user-mentions{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 10px}
.user-mention-card{display:inline-flex;align-items:center;gap:8px;max-width:100%;padding:6px 10px;border:1px solid #ffffff30;border-radius:10px;background:#ffffff14;color:#fff;font-size:13px;line-height:1.3}
.user-mention-card.is-folder{background:#f6c45324;border-color:#f6c4538c;color:#fff3d1}
.user-mention-card .source-icon{width:18px;height:18px;flex:none}
.user-mention-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:340px;font-weight:600}
.user-mention-tag{flex:none;font-size:11px;font-weight:600;padding:1px 7px;border-radius:999px;background:#ffffff1c;color:var(--muted)}
.user-mention-card.is-folder .user-mention-tag{background:#f6c45333;color:#ffe29a}
.message.assistant{padding:0 21px}
.message.assistant h2{display:flex;align-items:center;gap:8px}
.message.assistant h2:before{content:"A";display:grid;place-items:center;flex:none;width:24px;height:24px;border-radius:50%;font-size:14px;font-weight:700;color:#3a155e;background:#e6d2ff;box-shadow:none}

.message-text{line-height:1.65;font-size:16px;white-space:pre-wrap}.message.assistant .message-text{white-space:normal}
.message-text>*{margin:0 0 1em}.message-text>:last-child,.md-quote>:last-child,li>:last-child{margin-bottom:0}.message-text>:first-child{margin-top:0}
.message-text p{margin:0 0 1em}.message.assistant .message-text>p:first-child{font-size:17.5px;line-height:1.6;color:var(--text-main)}.md-heading{font-size:1.1em;font-weight:700;line-height:1.4;color:#fff}h4.md-heading{font-size:1em}
.message-text strong{font-weight:700;color:#fff}.message-text em{font-style:italic}
.message-text ul,.message-text ol{padding-left:1.5em}.message-text li{margin:0 0 .4em}.message-text li:last-child{margin-bottom:0}.message-text li::marker{color:var(--accent)}.message-text li>ul,.message-text li>ol{margin:6px 0 0}
.md-quote{padding:2px 0 2px 16px;border-left:3px solid #e6d2ff80;color:var(--muted)}.md-quote>*{margin:0 0 10px}
.md-code{font-family:Consolas,'Cascadia Mono',monospace;font-size:.9em;padding:2px 6px;border-radius:6px;background:#3a1f68;overflow-wrap:anywhere}
.message-text pre{overflow-x:auto;padding:12px 16px;border-radius:12px;background:#12042b;border:1px solid #ffffff40;white-space:pre;overflow-wrap:normal;scrollbar-color:#9f7cbd #28113f}.message-text pre code{font-family:Consolas,'Cascadia Mono',monospace;font-size:14px;line-height:1.6}
.md-table{overflow-x:auto;max-width:100%;scrollbar-color:#9f7cbd #28113f}.md-table table{border-collapse:collapse;min-width:100%;font-size:14px;line-height:1.5}.md-table th,.md-table td{padding:8px 12px;border:1px solid #ffffff30;text-align:left;vertical-align:top;overflow-wrap:normal}.md-table th{background:#ffffff1a;font-weight:600}
.message-text hr{height:1px;border:0;background:#ffffff40}
.message-state{font-size:14px;color:var(--muted);margin:10px 0 0}
.thinking{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin:4px 0 6px}.thinking-dots{display:inline-flex;align-items:center;gap:6px;height:16px}.thinking-dot{width:8px;height:8px;border-radius:50%;background:var(--accent);opacity:.5;animation:dot-wave 1.2s ease-in-out infinite}.thinking-dot:nth-child(2){animation-delay:.15s}.thinking-dot:nth-child(3){animation-delay:.3s}.thinking-label{font-size:14px;line-height:1.4;color:var(--muted)}
@keyframes dot-wave{0%,60%,100%{transform:translateY(0);opacity:.45}30%{transform:translateY(-5px);opacity:1}}
.sources{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:12px;margin-top:18px}
.source{position:relative;display:flex;align-items:flex-start;gap:12px;min-width:0;min-height:44px;padding:14px 46px 14px 14px;border:1px solid var(--line-strong);border-radius:14px;background:var(--surface);color:inherit;text-decoration:none;overflow-wrap:anywhere;transition:background .2s,transform .2s}
.source:hover{background:var(--surface-hover);transform:translateY(-1px)}
.source-icon{flex:none;width:34px;height:34px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.kind-doc{color:#7db4ff}.kind-sheet{color:#5fd48a}.kind-slide{color:#ffc247}.kind-pdf{color:#ff8a80}.kind-other{color:#c3b2e0}.kind-folder{color:#f6c453}
.source-body{display:flex;flex-direction:column;align-items:flex-start;gap:4px;min-width:0;flex:1}
.source-name{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;line-clamp:2;overflow:hidden;font-size:14px;font-weight:600;line-height:1.4}
.source-meta{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px;line-height:1.4;color:var(--muted)}
.source-tag{font-size:14px;line-height:1.3;padding:1px 8px;border:1px solid var(--line-strong);border-radius:999px;color:var(--muted)}
.source-open{font-size:14px;font-weight:600;line-height:1.4;color:var(--accent);text-decoration:underline;text-underline-offset:3px}
.source-num{position:absolute;top:10px;right:10px;display:inline-grid;place-items:center;min-width:26px;height:26px;padding:0 6px;box-sizing:border-box;border-radius:999px;font-size:14px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1;background:var(--accent);color:#260d44}
.source.flash{background:#3d2470;box-shadow:inset 0 0 0 2px #f4db99}
.source-others{margin-top:4px;border:1px solid var(--line);border-radius:12px;padding:8px 10px;background:#ffffff08}
.source-others-label{cursor:pointer;font-size:13px;font-weight:600;color:var(--muted);padding:4px 2px;list-style-position:inside}
.source-others[open] .source-others-label{margin-bottom:10px}
.source-others .source+.source{margin-top:10px}
.coverage-warning{display:flex;align-items:flex-start;gap:10px;margin:14px 0 0;padding:10px 14px;border:1px solid #ffc98a8c;border-radius:12px;background:#3b2410;color:#ffe3c2;font-size:14px;line-height:1.5}.coverage-warning svg{width:18px;height:18px;flex:none;margin-top:1px;stroke:currentColor}
.cite{display:inline;min-height:0;padding:0 4px;margin:0 1px;border:0;border-radius:6px;background:#e6d2ff26;box-shadow:none;color:var(--accent);font-weight:700;font-size:1em;line-height:1;vertical-align:baseline;text-decoration:underline;text-underline-offset:3px;position:relative}.cite:hover{background:#e6d2ff4d}.cite:before{content:"";position:absolute;inset:-12px -6px}
.panel h2{font-size:15px;font-weight:600;margin:0}.panel-hint{margin:0;font-size:14px;line-height:1.6;color:var(--muted)}
.panel-list{display:flex;flex-direction:column;gap:12px}
.dock{flex:none;width:100%;padding:6px 28px max(18px,env(safe-area-inset-bottom));overflow:visible;scrollbar-gutter:stable both-edges}
.composer-wrap{position:relative}
.mention-chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px}
.mention-chip{display:inline-flex;align-items:center;gap:6px;max-width:100%;padding:4px 8px 4px 10px;border:1px solid var(--line-strong);border-radius:999px;background:var(--surface);color:var(--text-main);font-size:13px;line-height:1.3}
.mention-chip.is-folder{background:#f6c45322;border-color:#f6c45399;color:#fff3d1}
.mention-chip .source-icon{width:16px;height:16px}
.mention-chip-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:260px;font-weight:600}
.mention-chip button{min-height:22px;width:22px;height:22px;padding:0;border-radius:50%;background:transparent;color:var(--muted);box-shadow:none;font-size:15px;line-height:1}
.mention-chip.is-folder button{color:#ffe29a}
.mention-chip button:hover{background:#ffffff1f;color:var(--text-main)}
.mention-menu{position:absolute;left:0;right:0;bottom:calc(100% + 8px);z-index:40;max-height:264px;overflow-y:auto;padding:6px;border:1px solid var(--line-strong);border-radius:16px;background:var(--workspace-surface,#241e34);box-shadow:0 18px 40px -12px #080014cc;scrollbar-color:#9f7cbd #28113f}
.mention-head{padding:6px 10px;font-size:12px;color:var(--muted)}
.mention-opt{display:flex;align-items:center;gap:10px;width:100%;min-height:44px;padding:8px 10px;border:1px solid transparent;border-radius:10px;background:transparent;color:var(--text-main);text-align:left;justify-content:flex-start;box-shadow:none;font-weight:400}
.mention-opt.is-folder{background:#f6c45312;border-color:#f6c45333}
.mention-opt:hover,.mention-opt[aria-selected=true]{background:var(--surface-hover);border-color:var(--line-strong)}
.mention-opt.is-folder:hover,.mention-opt.is-folder[aria-selected=true]{background:#f6c45329;border-color:#f6c45399}
.mention-opt .source-icon{width:24px;height:24px}
.mention-opt-body{display:flex;flex-direction:column;min-width:0;flex:1;gap:2px}
.mention-opt-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px;font-weight:600}
.mention-opt-meta{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px;color:var(--muted)}
.mention-opt-badge{flex:none;font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:#f6c45329;color:#ffe29a;border:1px solid #f6c45366}
.jump-row{display:flex;justify-content:center}.jump-row button{font-size:14px;min-height:36px;margin-bottom:8px}
.meta{display:flex;align-items:center;gap:14px;margin:0 0 8px;padding:0 21px;font-size:14px;color:var(--muted)}
.status{font-size:14px;color:var(--muted);line-height:1.5;margin:0;min-height:20px;flex:1;min-width:0}.meta .keyboard{white-space:nowrap}.count{font-variant-numeric:tabular-nums;white-space:nowrap}
.status[data-busy=true]{display:flex;align-items:center;gap:10px}.status[data-busy=true]:before{content:"";width:16px;height:16px;border:2px solid #ffffff30;border-top-color:#eedcff;border-radius:50%;animation:loading-turn 1s linear infinite;flex:none}
.undo-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;padding:6px 6px 6px 21px;border:1px solid var(--line-strong);border-radius:16px;background:var(--surface);font-size:14px}.undo-bar button{min-height:36px;padding:6px 14px}
.composer-link{align-self:center;flex:none;font-size:14px;white-space:nowrap}textarea:disabled{cursor:not-allowed}
.scope-line{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;margin:0 0 8px;padding:0 21px;font-size:14px;line-height:1.5;color:var(--muted)}.scope-line a{min-height:24px}
p.error{display:flex;align-items:flex-start;gap:10px;margin:0 0 10px;padding:10px 14px;border:1px solid #ff8f7acc;border-radius:14px;background:#4a1a22;color:#ffe0d8;font-size:14px;font-weight:500;line-height:1.5;min-height:0;flex:none}p.error svg{width:20px;height:20px;flex:none;margin-top:1px;stroke:#ff9d8a;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.actions button{min-height:44px;font-size:14px;padding:8px 16px}.actions .copy-btn{min-width:200px}
.help-btn{width:100%;height:44px;min-height:44px;margin-top:auto;padding-top:0;padding-bottom:0}
.dock>*{max-width:var(--col);margin-left:auto;margin-right:auto}
.help-dialog{width:min(640px,calc(100vw - 32px));max-height:calc(100dvh - 48px);padding:0;border:1px solid var(--line-strong);border-radius:22px;background:#2a1448;color:#fff;box-shadow:none}.help-dialog::backdrop{background:#0c0220b3}
.help-box{display:flex;flex-direction:column;gap:14px;padding:24px;max-height:calc(100dvh - 50px);overflow-y:auto}.help-box h2{margin:0;font-size:20px}.help-box p{margin:0;font-size:14px;line-height:1.6;color:var(--muted)}
.help-box details{border:1px solid var(--line-strong);border-radius:14px;background:#321a5a}.help-box summary{cursor:pointer;min-height:44px;padding:12px 16px;font-size:15px;font-weight:600;line-height:1.4;list-style-position:inside}.help-box summary:focus-visible{outline:3px solid #f4db99}.help-box details p{padding:0 16px 14px}
.composer{display:flex;align-items:flex-end;gap:10px;padding:10px 10px 10px 20px;border:1px solid #ffffff6b;border-radius:30px;background:linear-gradient(125deg,#3b21595e,#27113d94);box-shadow:var(--edge),0 22px 50px -20px #080014e6;backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px)}
textarea{display:block;flex:1;min-width:0;height:44px;max-height:160px;resize:none;border:0;background:transparent;padding:10px 0;color:#fff;caret-color:var(--accent);line-height:24px}textarea:focus{outline:none}.composer:focus-within{border-color:#f4db99aa}textarea::placeholder{color:#e3d4f3}
.buttons{display:flex;gap:8px;flex:none}.buttons button{width:44px;height:44px;padding:0;border-radius:50%}
@keyframes loading-turn{to{transform:rotate(360deg)}}
@media(min-width:1100px){
.message.assistant{cursor:pointer}.message.assistant.active h2:before{box-shadow:inset 0 1px 1px #fff,0 0 0 3px #e6d2ff55,0 0 20px #e6d2ff99}
.message .sources{display:none}
}
@media(max-width:1099px){
.app{grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}
.panel{display:none}
.rail{flex-direction:row;flex-wrap:nowrap;align-items:center;gap:12px;min-height:64px;max-height:64px;padding:10px 16px;border-right:0;border-bottom:1px solid #ffffff22}
.provider{display:none}
.app-nav{order:2;flex:0 1 340px;margin:0 0 0 auto;flex-direction:row;gap:4px;padding:4px;border:1px solid var(--line);border-radius:16px;background:#ffffff0f}.app-nav .nav-item{flex:1;justify-content:center;min-height:44px;padding:6px 12px;border-radius:12px}.app-nav .nav-item[aria-current=page]:before{display:none}.side-sep{display:none}
.rail-actions{order:3;flex-direction:row}.rail-actions #clear,.rail-actions #save-chat{width:44px;padding:0;border-radius:50%}.rail-actions #clear .label,.rail-actions #save-chat .label{display:none}.saved-section{display:none}
.help-btn{order:4;width:44px;padding:0;border-radius:50%;margin:0;flex:none}.help-btn span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
}
@media(max-width:699px){
:root{--tabbar-h:64px}
.rail{padding:10px 14px;backdrop-filter:none;-webkit-backdrop-filter:none}
.rail-actions{margin-left:auto}
.app-nav{position:fixed;left:0;right:0;bottom:0;z-index:30;order:0;flex:none;margin:0;gap:0;padding:6px 10px calc(6px + env(safe-area-inset-bottom));min-height:var(--tabbar-h);border:0;border-top:1px solid var(--line);border-radius:0;background:linear-gradient(180deg,#3a225ae6,#25103fee);backdrop-filter:blur(24px) saturate(145%);-webkit-backdrop-filter:blur(24px) saturate(145%);box-shadow:0 -14px 34px -22px #080014e6}
.app-nav .nav-item{flex-direction:column;justify-content:center;gap:2px;min-height:48px;padding:4px 8px;font-size:14px;text-align:center}.app-nav .nav-label{flex:none}
.app-nav .nav-item[aria-current=page]:before{display:block;left:22%;right:22%;top:0;bottom:auto;width:auto;height:3px;border-radius:0 0 3px 3px}
.nav-badge{font-size:14px;padding:1px 7px}.nav-dot{position:absolute;top:8px;right:calc(50% - 38px)}
.chat{padding-bottom:calc(var(--tabbar-h) + env(safe-area-inset-bottom))}
.conversation{padding:20px 14px 12px}.empty{padding:8px 0 20px}.empty h1{font-size:28px;margin-bottom:28px}.empty p{font-size:14px;margin-bottom:20px}
.suggestions button{text-align:left}
.dock{padding:6px 14px 12px}.help-dialog{width:100vw;max-width:100vw;height:100dvh;max-height:100dvh;border-radius:0;border:0}.help-box{max-height:100dvh;height:100%;padding:20px 16px calc(20px + env(safe-area-inset-bottom))}.meta .keyboard{display:none}
.sources{grid-template-columns:1fr}.message.user{max-width:92%}.message{margin-bottom:24px}.message-text{font-size:16px}.message.assistant{padding:0 17px}
.actions{display:grid;grid-template-columns:1fr}.actions .copy-btn{min-width:0}
.jump-row button{min-height:44px}.composer{padding-left:16px}
.meta,.notice,.scope-line{padding-left:17px;padding-right:17px}.undo-bar{padding-left:17px}
}
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){.composer,.rail{background:#38204f}
@media(max-width:699px){.app-nav{background:#2e1848;backdrop-filter:none;-webkit-backdrop-filter:none}}}
@media(prefers-reduced-transparency:reduce){.composer,.rail{background:#38204f;backdrop-filter:none;-webkit-backdrop-filter:none}
@media(max-width:699px){.app-nav{background:#2e1848;backdrop-filter:none;-webkit-backdrop-filter:none}}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;animation:none!important;transition:none!important}.source:hover,.suggestions button:hover{transform:none}}
.theme-btn{width:100%;margin-top:8px}.theme-btn .ico-moon{display:none}
html[data-theme=light] .theme-btn .ico-sun{display:none}html[data-theme=light] .theme-btn .ico-moon{display:block}
@media(max-width:1099px){.theme-btn{order:5;width:44px;height:44px;padding:0;border-radius:50%;margin:0;flex:none}.theme-btn span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}}
@media(max-width:479px){.brand-name{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}}
@media(max-width:699px),(pointer:coarse){.meta .keyboard{display:none}}
/* Tema claro. Contrato com a tela de Configuracao: atributo data-theme ('light'|'dark') em <html>, escolha em localStorage['dw-theme'], aplicado por script inline no head antes da pintura. */
html[data-theme=light]{color:#260d44;background:#f4effd;color-scheme:light;--muted:#5b4478;--accent:#5a2cc8;--line:#260d4433;--glass:#fff;--glass-strong:#f1e9ff;--text-main:#260d44;--surface:#fff;--surface-hover:#ece2ff;--line-strong:#8466d0;--edge:none}
html[data-theme=light] body{background:radial-gradient(ellipse at 12% 8%,#d9d0f833,transparent 36%),radial-gradient(ellipse at 80% 24%,#e2cffa33,transparent 34%),linear-gradient(135deg,#f7f3ff,#efe7fc 70%,#f4eeff)}
html[data-theme=light] button:focus-visible,html[data-theme=light] a:focus-visible,html[data-theme=light] textarea:focus-visible,html[data-theme=light] [tabindex]:focus-visible,html[data-theme=light] .help-box summary:focus-visible{outline-color:#4b1fb8}
html[data-theme=light] button{background:#6A38E8;color:#fff;box-shadow:0 5px 14px -8px #4a2a8a99}html[data-theme=light] button:hover{background:#5a2bd0}
html[data-theme=light] .secondary{background:#fff;border-color:#8466d0;color:#260d44;box-shadow:none}html[data-theme=light] .secondary:hover,html[data-theme=light] .suggestions button:hover,html[data-theme=light] .source:hover{background:#ece2ff}
html[data-theme=light] .rail-actions #clear,html[data-theme=light] .rail-actions #save-chat{background:#fff;border-color:#8466d0;box-shadow:none}html[data-theme=light] .rail-actions #clear:hover,html[data-theme=light] .rail-actions #save-chat:hover{background:#ece2ff}html[data-theme=light] .rail-actions #save-chat.saved-ok{border-color:#15803d;color:#14532d}
html[data-theme=light] .saved-open{color:#260d44;background:transparent;box-shadow:none}html[data-theme=light] .saved-open:hover{background:#6a38e817}html[data-theme=light] .saved-open[aria-current=true]{background:#e6dafc;border-color:#8466d0}html[data-theme=light] .saved-del{background:transparent;color:#5b4478;box-shadow:none}html[data-theme=light] .saved-del:hover{background:#fdecea;color:#b42318}
html[data-theme=light] .button-primary{background:#6A38E8;color:#fff;box-shadow:0 8px 20px -12px #4a2a8a99}html[data-theme=light] .button-primary:hover{background:#5a2bd0}
html[data-theme=light] .rail{background:#ffffffd9;box-shadow:none}html[data-theme=light] .panel{background:#fff}html[data-theme=light] .rail{border-color:#260d4426}html[data-theme=light] .panel{border-color:#260d4426;scrollbar-color:#8466d0 #ece2ff}
html[data-theme=light] .conversation,html[data-theme=light] .md-table,html[data-theme=light] .message-text pre{scrollbar-color:#8466d0 #ece2ff}
html[data-theme=light] .brand-mark svg{filter:drop-shadow(0 0 1px rgba(38,13,68,.4)) drop-shadow(0 2px 4px rgba(106,56,232,.28))}
html[data-theme=light] .provider{background:#fff}
html[data-theme=light] .app-nav .nav-item{color:#260d44}html[data-theme=light] .app-nav .nav-item:hover{background:#6a38e81a}html[data-theme=light] .app-nav .nav-item[aria-current=page]{background:#e6dafc;border-color:#8466d0;box-shadow:none}html[data-theme=light] .app-nav .nav-item[aria-current=page]:before{background:#6A38E8}
html[data-theme=light] .nav-badge{background:#fff3dc;border-color:#b45309;color:#6b3300}html[data-theme=light] .nav-dot{background:#15803d;box-shadow:0 0 0 3px #15803d33}
html[data-theme=light] .side-sep{background:#260d4426}
html[data-theme=light] .suggestions button{color:#260d44;background:#fff;border-color:#8466d0}
html[data-theme=light] .message.user{background:#ece2ff;border-color:transparent}
html[data-theme=light] .user-mention-card{background:#ffffffd9;border-color:#8466d066;color:#260d44}
html[data-theme=light] .user-mention-card.is-folder{background:#fff4d6;border-color:#c97b14;color:#5c3400}
html[data-theme=light] .user-mention-tag{background:#6a38e817;color:#5b4478}
html[data-theme=light] .user-mention-card.is-folder .user-mention-tag{background:#f6c45344;color:#6b3b00}
html[data-theme=light] .message.assistant h2:before{color:#fff;background:#6A38E8;box-shadow:none}html[data-theme=light] .message.assistant.active h2:before{box-shadow:0 0 0 3px #6a38e844}
html[data-theme=light] .md-heading,html[data-theme=light] .message-text strong{color:#260d44}
html[data-theme=light] .md-quote{border-left-color:#6A38E8;background:#6a38e80f;color:var(--muted)}
html[data-theme=light] .md-code{background:#6a38e81a;color:#260d44}
html[data-theme=light] .message-text pre{background:#fff;border-color:#b9a6e6;color:#260d44}
html[data-theme=light] .md-table th,html[data-theme=light] .md-table td{border-color:#b9a6e6}html[data-theme=light] .md-table th{background:#ece2ff}
html[data-theme=light] .message-text hr{background:#260d4440}
html[data-theme=light] .source{background:#fff;border-color:#8466d0}html[data-theme=light] .source.flash{background:#fff3c4;box-shadow:inset 0 0 0 2px #6A38E8}html[data-theme=light] .kind-doc{color:#1a56c4}html[data-theme=light] .kind-sheet{color:#12803f}html[data-theme=light] .kind-slide{color:#9a5b00}html[data-theme=light] .kind-pdf{color:#c0291f}html[data-theme=light] .kind-other{color:#6b5585}html[data-theme=light] .kind-folder{color:#b4690e}
html[data-theme=light] .source-num{background:#6A38E8;color:#fff}
html[data-theme=light] .source-others{background:#f7f3ff;border-color:#260d4426}
html[data-theme=light] .coverage-warning{background:#fff3dc;border-color:#b45309;color:#5c2e00}
html[data-theme=light] .cite{background:#6a38e81a;color:#5a2cc8;box-shadow:none}html[data-theme=light] .cite:hover{background:#6a38e833}
html[data-theme=light] .status[data-busy=true]:before{border-color:#260d4430;border-top-color:#6A38E8}
html[data-theme=light] .undo-bar{background:#fff;border-color:#8466d0}
html[data-theme=light] p.error{background:#fdecea;border-color:#b42318;color:#7a1208}html[data-theme=light] p.error svg{stroke:#b42318}
html[data-theme=light] .help-dialog{background:#fff;color:#260d44;border-color:#8466d0;box-shadow:none}html[data-theme=light] .help-dialog::backdrop{background:#260d4499}
html[data-theme=light] .help-box details{background:#faf7ff;border-color:#8466d0}
html[data-theme=light] .composer{background:#fff;border-color:#8466d0;box-shadow:0 16px 36px -22px #4a2a8a80;backdrop-filter:none;-webkit-backdrop-filter:none}html[data-theme=light] .composer:focus-within{border-color:#6A38E8}
html[data-theme=light] .mention-menu{background:#fff;border-color:#8466d0;box-shadow:0 16px 36px -14px #4a2a8a55;scrollbar-color:#8466d0 #ece2ff}
html[data-theme=light] .mention-opt{color:#260d44;background:transparent;box-shadow:none}
html[data-theme=light] .mention-opt.is-folder{background:#fff8e6;border-color:#e5b869}
html[data-theme=light] .mention-opt:hover,html[data-theme=light] .mention-opt[aria-selected=true]{background:#ece2ff;border-color:#8466d0}
html[data-theme=light] .mention-opt.is-folder:hover,html[data-theme=light] .mention-opt.is-folder[aria-selected=true]{background:#ffefc7;border-color:#b4690e}
html[data-theme=light] .mention-opt-badge{background:#fff0c7;color:#7a4500;border-color:#c97b14}
html[data-theme=light] .mention-chip{background:#fff;border-color:#8466d0;color:#260d44}
html[data-theme=light] .mention-chip.is-folder{background:#fff4d6;border-color:#c97b14;color:#5c3400}
html[data-theme=light] .mention-chip button{background:transparent;color:#5b4478;box-shadow:none}
html[data-theme=light] .mention-chip.is-folder button{color:#8a4f06}
html[data-theme=light] .mention-chip button:hover{background:#ece2ff;color:#260d44}
html[data-theme=light] textarea{color:#260d44;caret-color:#6A38E8}html[data-theme=light] textarea::placeholder{color:#6b5585}
@media(max-width:699px){html[data-theme=light] .app-nav{background:#ffffffee;border-top-color:#260d4426;box-shadow:0 -12px 30px -22px #4a2a8a80}}
/* Keep the conversation in the same workspace as the search overview. */
:root{--workspace-bg:#191526;--workspace-rail:#201a2f;--workspace-surface:#241e34;--workspace-edge:#514665}
html[data-theme=light]{--workspace-bg:#f7f6fb;--workspace-rail:#eeebf6;--workspace-surface:#fff;--workspace-edge:#d8cfe8}
body,html[data-theme=light] body{background:var(--workspace-bg)}
.rail,html[data-theme=light] .rail{background:var(--workspace-rail);box-shadow:none;border-color:var(--workspace-edge);backdrop-filter:none;-webkit-backdrop-filter:none}
.panel,html[data-theme=light] .panel{background:var(--workspace-surface);border-color:var(--workspace-edge)}
.composer,html[data-theme=light] .composer{background:var(--workspace-surface);border-color:var(--workspace-edge);backdrop-filter:none;-webkit-backdrop-filter:none}
.app-nav .nav-item{border-radius:8px}
.empty{align-items:flex-start;text-align:left;justify-content:center}
.empty h1{margin:0 0 20px;max-width:24ch;font-size:clamp(27px,4vw,42px);font-weight:650}
.empty-setup{align-items:flex-start;margin:0 0 18px}
.suggestions{justify-content:flex-start}
.suggestions button{border-radius:8px;text-align:left}
@media(max-width:699px){.app-nav .nav-item{font-size:13px}}
/* Keep the message list and composer available in short or narrow windows. */
.chat,.dock,.scope-line,.composer{min-width:0}
.scope-line,.status{overflow-wrap:anywhere}
.conversation{min-height:100px}
@media(min-width:1100px){
 .app{grid-template-columns:var(--rail-w) minmax(0,1fr) clamp(248px,23vw,320px)}
 .rail{overflow-y:auto}
}
@media(max-width:699px){
 .composer{flex-wrap:wrap;gap:6px;padding:6px 8px 6px 12px}
 .composer-link{flex:1 1 100%;order:1;white-space:normal;min-height:24px;overflow-wrap:anywhere}
 .scope-line{padding-inline:8px}
 .scope-line a{align-content:center;min-height:32px}
 textarea{max-height:min(160px,24dvh)}
}
@media(max-height:550px){
 .dock{padding-block:4px 8px}
 .meta,.scope-line{gap:2px 8px;margin-block:0 4px}
 .scope-line a{min-height:24px}
 .conversation{padding-top:12px;padding-bottom:8px}
 .dock textarea{max-height:min(120px,20dvh)}
}
@media(max-height:440px) and (max-width:699px){
 :root{--tabbar-h:52px}
 .rail{min-height:54px;max-height:54px;padding-block:4px}
 .app-nav{padding-block:2px calc(2px + env(safe-area-inset-bottom))}
 .app-nav .nav-item{min-height:44px}
 .conversation .empty{justify-content:flex-start}
}
</style>
<script nonce="__SESSION__">
(function(){var t=null;try{t=localStorage.getItem('dw-theme');}catch(e){t=null;}
if(t!=='light'&&t!=='dark'){t=(window.matchMedia&&window.matchMedia('(prefers-color-scheme: light)').matches)?'light':'dark';}
document.documentElement.setAttribute('data-theme',t);})();
</script>
</head>
<body>
<div class="app">
<aside class="rail" aria-label="Navegação">
<div class="brand"><span class="brand-mark"><svg viewBox="80 115 1770 1700" aria-hidden="true"><rect x="90" y="445" width="338" height="337" rx="38" fill="#6A38E8"/><path fill="#5BBBEC" d="M1077 163A38 38 0 0 1 1135 130L1678 421C1780 476 1840 580 1840 693V1110C1840 1040 1795 975 1732 941L1118 614C1095 601 1077 575 1077 547Z"/><path fill="#6A38E8" d="M689 913H1039A38 38 0 0 1 1077 951V1273C1077 1305 1112 1325 1135 1307L1728 990C1745 981 1748 957 1732 941C1795 975 1840 1040 1840 1110V1240C1840 1352 1778 1457 1678 1510L1135 1800C1112 1812 1077 1795 1077 1768V1376C1077 1355 1060 1338 1039 1338H689A38 38 0 0 1 651 1300V951A38 38 0 0 1 689 913Z"/></svg></span><span class="brand-name">Documenta Works</span></div>
<nav class="app-nav" aria-label="Seções"><span class="nav-item" aria-current="page"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg><span class="nav-label">Conversa</span></span><a class="nav-item" href="../"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg><span class="nav-label">Visão geral</span></a></nav><hr class="side-sep">
<nav class="rail-actions" aria-label="Conversa"><button id="clear" class="secondary" aria-label="Nova conversa" disabled><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg><span class="label">Nova conversa</span></button><button id="save-chat" class="secondary" type="button" aria-label="Salvar chat" disabled><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><path d="M17 21v-8H7v8M7 3v5h8"/></svg><span class="label" id="save-chat-label">Salvar chat</span></button></nav>
<section id="saved-chats-section" class="saved-section" aria-label="Conversas salvas" hidden><h2 class="saved-heading">Conversas salvas</h2><div id="saved-chats-list" class="saved-list"></div></section>
<button id="help-open" class="help-btn secondary" type="button" aria-haspopup="dialog" aria-label="Precisa de ajuda?"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17h.01"/></svg><span>Precisa de ajuda?</span></button>
<button id="theme-toggle" class="theme-btn secondary" type="button" aria-label="Usar tema claro" aria-pressed="false"><svg class="ico-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/></svg><svg class="ico-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg><span id="theme-label">Tema claro</span></button>
<span id="provider" class="provider">Assistente</span>
</aside>
<main class="chat">
<section id="conversation" class="conversation" aria-label="Mensagens da conversa" tabindex="0">
<div id="empty" class="empty"><h1>Converse com seus documentos</h1><div id="empty-setup" class="empty-setup" hidden><p id="empty-setup-text"></p><a class="button-primary" href="../">Abrir configuração</a></div><div class="suggestions" aria-label="Sugestões de perguntas"><button class="secondary" type="button">Quais são as decisões mais recentes do projeto?</button><button class="secondary" type="button">Encontre orientações para começar.</button><button class="secondary" type="button">Resuma os próximos passos documentados.</button></div></div>
<div id="messages"></div>
</section>
<div class="dock">
<div class="jump-row"><button id="jump" class="secondary" hidden>Ver mensagens recentes</button></div>
<div class="meta"><p id="status" class="status" role="status" aria-live="polite" aria-atomic="true">Verificando se o assistente está disponível…</p><span class="keyboard">Enter envia · Shift+Enter nova linha</span><span id="count" class="count">0 / 900</span></div>
<p id="undo" class="undo-bar" role="status" aria-live="polite" hidden><span id="undo-text"></span><button id="undo-btn" type="button" class="secondary">Desfazer</button></p>
<p id="scope-line" class="scope-line" hidden><span id="scope-text"></span><a id="scope-change" href="../#configuracao">Alterar pastas</a></p>
<p id="error" class="status error" role="alert" hidden></p>
<div class="composer-wrap">
<div id="mention-menu" class="mention-menu" role="listbox" aria-label="Mencionar documento" hidden></div>
<div id="mention-chips" class="mention-chips" aria-label="Documentos mencionados" hidden></div>
<form id="form" class="composer">
<label for="message" class="sr">Sua pergunta</label>
<textarea id="message" maxlength="900" rows="1" placeholder="Escreva sua pergunta (digite @ para mencionar uma pasta ou documento)" aria-describedby="count"></textarea>
<a id="config-link" class="composer-link" href="../" hidden>Ir para a configuração</a>
<div class="buttons"><button id="cancel" type="button" class="secondary" aria-label="Interromper" hidden disabled><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2"/></svg><span class="sr">Interromper</span></button><button id="send" type="submit" aria-label="Enviar" disabled><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7"/></svg><span class="sr">Enviar</span></button></div>
</form>
</div>
</div>
</main>
<dialog id="help-dialog" class="help-dialog" aria-labelledby="help-title"><div class="help-box"><h2 id="help-title">Precisa de ajuda?</h2><p>Toque em uma pergunta para ver a resposta.</p>
<details><summary>Não tenho o arquivo da TI</summary><p>Vá em Configuração, no passo 1, e use a opção "Não tem esse arquivo?".</p></details>
<details><summary>O Google mostrou um erro</summary><p>Confira se você entrou com o e-mail do trabalho. Se o erro continuar, peça à TI para liberar o acesso.</p></details>
<details><summary>Não encontro minha pasta</summary><p>Na Configuração, no passo 3, busque pelo nome, olhe em "Compartilhados comigo" ou cole o link da pasta.</p></details>
<details><summary>A preparação está demorando</summary><p>É normal quando há muitas pastas. Deixe a tela de configuração aberta.</p></details>
<details><summary>O assistente não achou meu documento</summary><p>Confira se a pasta aparece em "Procurando em". Se não aparecer, adicione no passo 3 da Configuração.</p></details>
<details><summary>Custos e privacidade</summary><p>Usa sua conta e créditos do assistente escolhido (Codex, Claude Code ou Kiro). A conversa não é salva automaticamente: ela só é guardada neste computador se você escolher salvar o chat ou confirmar ao fechar o aplicativo.</p></details>
<button id="help-close" type="button">Fechar</button></div></dialog>
<aside id="panel" class="panel" aria-label="Fontes da resposta">
<h2>Fontes</h2>
<p id="panel-empty" class="panel-hint">As fontes da resposta aparecem aqui.</p>
<div id="source-list" class="panel-list" aria-live="polite" aria-atomic="false"></div>
</aside>
</div>
<script nonce="__SESSION__">
'use strict';
const token = '__SESSION__';
const $ = id => document.getElementById(id);
const svgNS = 'http://www.w3.org/2000/svg';
const pane = $('conversation');
const input = $('message');
let clearing = null, state = null, mutation = false, awaitingTurn = false, composing = false;
let timer = null, polling = false, failures = 0, active = true, pinned = true;
let epoch = 0, activeId = null, panelKey = null, lastAssistant = null;
const nodes = new Map();
const panelList = $('source-list');
const phases = {searching:'Buscando nos seus documentos…',expanding:'Ampliando busca em mais documentos…',connecting:'Conectando ao assistente…',answering:'O assistente está respondendo…',cancelling:'Interrompendo…'};
const endings = {pending:'Aguardando resposta…',streaming:'Respondendo…',complete:'',error:'Não foi possível concluir esta resposta.',cancelled:'Resposta interrompida'};
function text(node, value) { const next = String(value ?? ''); if (node.textContent !== next) node.textContent = next; }
function element(tag, className, content) { const node = document.createElement(tag); if(className) node.className = className; if(content !== undefined) text(node, content); return node; }
function bottom() { return pane.scrollHeight - pane.scrollTop - pane.clientHeight < 64; }
function scrollEnd() { pane.scrollTop = pane.scrollHeight; pinned = true; $('jump').hidden = true; }
pane.addEventListener('scroll', () => { pinned = bottom(); $('jump').hidden = pinned; }, {passive:true});
$('jump').addEventListener('click', scrollEnd);
function errorIcon() {
 const icon = document.createElementNS(svgNS,'svg'); icon.setAttribute('viewBox','0 0 24 24'); icon.setAttribute('aria-hidden','true');
 const circle = document.createElementNS(svgNS,'circle'); circle.setAttribute('cx','12'); circle.setAttribute('cy','12'); circle.setAttribute('r','9'); icon.append(circle);
 for(const d of ['M12 7.5v5','M12 16v.01']) { const path = document.createElementNS(svgNS,'path'); path.setAttribute('d',d); icon.append(path); }
 return icon;
}
function showError(message) {
 const box = $('error'); box.replaceChildren();
 if(message) box.append(errorIcon(), element('span','',message));
 box.hidden = !message;
}
const NORMAL_PLACEHOLDER = 'Escreva sua pergunta (digite @ para mencionar uma pasta ou documento)', MAX_MESSAGES = 32, MAX_MENTIONS = 5;
let mentions = [], mentionOpen = false, mentionItems = [], mentionIndex = 0, mentionAnchor = null, mentionTimer = null, mentionSeq = 0;
function lockReason() {
 if(!state || state.canSend) return null;
 if(state.provider?.available === false) return {text:'O assistente não está disponível agora.', link:true};
 if(Array.isArray(state.messages) && state.messages.length >= MAX_MESSAGES) return {text:'Esta conversa ficou longa. Comece uma nova conversa.', link:false};
 return {text:'Termine a configuração para começar a perguntar.', link:true};
}
function syncComposerLock() {
 const reason = lockReason();
 const placeholder = reason ? reason.text : NORMAL_PLACEHOLDER;
 input.disabled = Boolean(reason);
 if(input.placeholder !== placeholder) input.placeholder = placeholder;
 $('config-link').hidden = !(reason && reason.link);
}
function controls() {
 const busy = Boolean(state?.busy || awaitingTurn);
 const hasMessages = Array.isArray(state?.messages) && state.messages.length > 0;
 const isSavedClean = Boolean(state?.activeSavedId) && !state?.hasUnsavedChanges;
 syncComposerLock();
 $('send').disabled = !state?.canSend || busy || mutation || Boolean(clearing) || (!input.value.trim() && !mentions.length) || input.value.length > 900;
 $('clear').disabled = !state || busy || mutation || Boolean(clearing);
 const saveBtn = $('save-chat');
 saveBtn.disabled = !state || busy || mutation || Boolean(clearing) || !hasMessages || isSavedClean;
 saveBtn.classList.toggle('saved-ok', hasMessages && isSavedClean);
 const saveLabel = isSavedClean ? 'Chat salvo' : (state?.activeSavedId ? 'Atualizar chat' : 'Salvar chat');
 text($('save-chat-label'), saveLabel);
 saveBtn.setAttribute('aria-label', saveLabel);
 $('cancel').hidden = !state?.busy;
 $('cancel').disabled = !state?.busy || mutation || state?.phase === 'cancelling';
 for(const item of nodes.values()) if(!item.moreBtn.hidden) item.moreBtn.disabled = !state?.canSend || busy || mutation || Boolean(clearing);
 text($('count'), input.value.length + ' / 900');
 input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 160) + 'px';
}
const dateFormat = new Intl.DateTimeFormat('pt-BR',{dateStyle:'short',timeStyle:'short'});
function formatDate(raw) { const date = new Date(raw); return Number.isNaN(date.getTime()) ? String(raw) : dateFormat.format(date); }
function sourceURL(raw) {
 try { const url = new URL(raw); if(url.protocol !== 'https:' || !['docs.google.com','drive.google.com'].includes(url.hostname) || url.username || url.password || (url.port && url.port !== '443')) return null; return url.href; } catch { return null; }
}
const KIND_TEXT = {doc:'Documento',sheet:'Planilha',slide:'Apresenta\u00e7\u00e3o',pdf:'PDF',other:'Arquivo'};
const KIND_GLYPH = {doc:'M9.5 13h7M9.5 16.5h7',sheet:'M9 12h8M9 16h8M13 12v8',slide:'M9 12h8v6H9z',pdf:'M9.5 18v-5h2a1.4 1.4 0 0 1 0 2.8h-2',other:'M9.5 15h7'};
function sourceKind(label, href) {
 const text = String(label || '').toLowerCase();
 if(text.includes('pdf')) return 'pdf';
 if(text.includes('sheet') || text.includes('planilha')) return 'sheet';
 if(text.includes('slide') || text.includes('apresenta')) return 'slide';
 if(text.includes('docs') || text.includes('document')) return 'doc';
 const path = new URL(href).pathname;
 if(path.startsWith('/spreadsheets')) return 'sheet';
 if(path.startsWith('/presentation')) return 'slide';
 if(path.startsWith('/document')) return 'doc';
 return 'other';
}
function sourceIcon(kind) {
 const icon = document.createElementNS(svgNS,'svg'); icon.setAttribute('viewBox','0 0 24 24'); icon.setAttribute('class','source-icon kind-' + kind); icon.setAttribute('aria-hidden','true');
 const paths = kind === 'folder' ? ['M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'] : ['M7 3h7l5 5v13H7z','M14 3v5h5',KIND_GLYPH[kind] || KIND_GLYPH.other];
 for(const d of paths) { const path = document.createElementNS(svgNS,'path'); path.setAttribute('d',d); icon.append(path); }
 return icon;
}
function markCited(message) {
 const sources = message.sources || [];
 if(message.role === 'user' || message.status !== 'complete') return sources;
 const cited = new Set(Array.from(String(message.text ?? '').matchAll(/\[(\d{1,3})\]/g), match => match[1]));
 if(!sources.some(source => cited.has(String(source.number)))) return sources;
 return sources.map(source => cited.has(String(source.number)) ? source : Object.assign({}, source, {other:true}));
}
function renderSources(target, sources) {
 target.replaceChildren();
 let others = null;
 for(const source of sources || []) {
  const holder = source.other ? (others ||= element('details','source-others')) : target;
  const href = typeof source.url === 'string' ? sourceURL(source.url) : null;
  if(!href) continue;
  const link = element('a','source'); link.href = href; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.referrerPolicy = 'no-referrer'; link.dataset.number = String(source.number ?? ''); if(source.version) link.title = 'Vers\u00e3o ' + String(source.version);
  const kind = sourceKind(source.formatLabel, href);
  const folder = Array.isArray(source.path) && source.path.length ? String(source.path[source.path.length - 1]) : '';
  const body = element('span','source-body');
  body.append(element('strong','source-name',String(source.name || 'Documento')), element('small','source-meta',[KIND_TEXT[kind],folder].filter(Boolean).join(' \u00b7 ')));
  if(source.contentRead === false) body.append(element('small','source-tag','s\u00f3 o nome foi lido'));
  body.append(element('span','source-open','Abrir'));
  link.append(sourceIcon(kind), body, element('span','source-num',String(source.number ?? '')));
  holder.append(link);
 }
 if(others) {
  others.prepend(element('summary','source-others-label','Outros candidatos encontrados (' + others.querySelectorAll('a.source').length + ')'));
  target.append(others);
 }
}
function warningIcon() {
 const icon = document.createElementNS(svgNS,'svg'); icon.setAttribute('viewBox','0 0 24 24'); icon.setAttribute('fill','none'); icon.setAttribute('stroke-width','2'); icon.setAttribute('stroke-linecap','round'); icon.setAttribute('stroke-linejoin','round'); icon.setAttribute('aria-hidden','true');
 for(const d of ['M12 3 2.5 20h19L12 3z','M12 10v4','M12 17.5v.01']) { const path = document.createElementNS(svgNS,'path'); path.setAttribute('d',d); icon.append(path); }
 return icon;
}
function setCoverage(item, message) {
 const custom = typeof message.coverage?.message === 'string' ? message.coverage.message.trim() : '';
 const warning = message.coverage?.complete === false ? (custom || 'Algumas partes não puderam ser lidas. Confira as fontes antes de decidir.') : '';
 if(item.coverageText === warning) return;
 item.coverageText = warning;
 item.coverage.replaceChildren();
 item.coverage.hidden = !warning;
 if(warning) item.coverage.append(warningIcon(), element('span','',warning));
}
function panelVisible() { return $('panel').getClientRects().length > 0; }
function flashCard(target) {
 target.scrollIntoView({block:'nearest'}); target.classList.add('flash'); target.focus({preventScroll:true});
 setTimeout(() => target.classList.remove('flash'),1500);
}
function findCard(container, number) { return Array.from(container.querySelectorAll('a.source')).find(link => link.dataset.number === number); }
function setActive(id) { activeId = id; syncPanel(); }
function syncPanel() {
 const id = activeId !== null && nodes.has(activeId) ? activeId : lastAssistant;
 const item = nodes.get(id);
 for(const [key,node] of nodes) node.root.classList.toggle('active', key === id && node.root.classList.contains('assistant'));
 const key = item ? id + '|' + item.sourceKey : '';
 if(key === panelKey) return;
 panelKey = key;
 renderSources(panelList, item ? item.data : []);
 $('panel-empty').hidden = panelList.children.length > 0;
}
function goToSource(item, number) {
 setActive(item.id);
 const target = findCard(panelVisible() ? panelList : item.sources, number);
 if(target) { const details = target.closest?.('details'); if(details) details.open = true; flashCard(target); }
}
function citeButton(item, number) {
 const button = element('button','cite','[' + number + ']'); button.type = 'button'; button.setAttribute('aria-label','Ver fonte ' + number);
 button.addEventListener('click',() => goToSource(item,number));
 return button;
}
const MD_INLINE = /`([^`\n]+)`|\[([^\]\n]+)\]\(([^)\s]+)\)|\*\*(?=\S)([\s\S]*?\S)\*\*|(?<!\w)__(?=\S)([\s\S]*?\S)__(?!\w)|\*(?=[^\s*])([^*\n]*?[^\s*])\*|(?<!\w)_(?=[^\s_])([^_\n]*?[^\s_])_(?!\w)|\[(\d{1,3})\]/g;
const MD_LIST = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;
const MD_HEADING = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/;
const MD_RULE = /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/;
const MD_FENCE = /^\s*```/;
const MD_QUOTE = /^\s{0,3}>\s?/;
const MD_TABLE_SEP = /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$/;
function mdLink(parent, label, url) {
 const href = sourceURL(url);
 if(!href) { parent.append(document.createTextNode(label)); return; }
 const link = element('a','md-link',label); link.href = href; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.referrerPolicy = 'no-referrer';
 parent.append(link);
}
function mdInline(parent, value, ctx) {
 let last = 0;
 for(const match of value.matchAll(MD_INLINE)) {
  const [all, code, label, url, bold1, bold2, em1, em2, cite] = match;
  if(cite !== undefined && !ctx.numbers.has(cite)) continue;
  if(match.index > last) parent.append(document.createTextNode(value.slice(last,match.index)));
  last = match.index + all.length;
  if(code !== undefined) parent.append(element('code','md-code',code));
  else if(cite !== undefined) parent.append(citeButton(ctx.item,cite));
  else if(label !== undefined) mdLink(parent,label,url);
  else {
   const node = document.createElement((bold1 ?? bold2) !== undefined ? 'strong' : 'em');
   mdInline(node, bold1 ?? bold2 ?? em1 ?? em2, ctx); parent.append(node);
  }
 }
 if(last < value.length) parent.append(document.createTextNode(value.slice(last)));
}
function mdLines(parent, lines, ctx) {
 lines.forEach((line, index) => { if(index) parent.append(document.createElement('br')); mdInline(parent,line,ctx); });
}
function mdIsBlockStart(line, next) {
 return MD_FENCE.test(line) || MD_HEADING.test(line) || MD_RULE.test(line) || MD_QUOTE.test(line) || MD_LIST.test(line) || mdIsTable(line,next);
}
function mdIsTable(line, next) { return line.includes('|') && next !== undefined && MD_TABLE_SEP.test(next) && next.includes('-'); }
function mdCells(line) { return line.trim().replace(/^\|/,'').replace(/\|$/,'').split('|').map(cell => cell.trim()); }
function mdTable(parent, lines, start, ctx) {
 const wrap = element('div','md-table'); const table = document.createElement('table');
 const head = document.createElement('thead'), headRow = document.createElement('tr');
 for(const cell of mdCells(lines[start])) { const th = document.createElement('th'); mdInline(th,cell,ctx); headRow.append(th); }
 head.append(headRow); table.append(head);
 const body = document.createElement('tbody'); let i = start + 2;
 while(i < lines.length && lines[i].trim() && lines[i].includes('|')) {
  const row = document.createElement('tr');
  for(const cell of mdCells(lines[i])) { const td = document.createElement('td'); mdInline(td,cell,ctx); row.append(td); }
  body.append(row); i += 1;
 }
 table.append(body); wrap.append(table); parent.append(wrap);
 return i;
}
function mdNextItem(lines, from) {
 let j = from; while(j < lines.length && !lines[j].trim()) j += 1;
 return j < lines.length ? j : -1;
}
function mdList(parent, lines, start, ctx) {
 const first = MD_LIST.exec(lines[start]); const base = first[1].length; const ordered = /\d/.test(first[2]);
 const list = document.createElement(ordered ? 'ol' : 'ul');
 if(ordered && Number(first[2].replace(/\D/g,'')) !== 1) list.start = Number(first[2].replace(/\D/g,''));
 let i = start;
 while(i < lines.length) {
  if(!lines[i].trim()) { const j = mdNextItem(lines,i); if(j < 0 || !MD_LIST.test(lines[j])) break; i = j; }
  const match = MD_LIST.exec(lines[i]);
  if(!match || match[1].length < base || (match[1].length === base && /\d/.test(match[2]) !== ordered)) break;
  if(match[1].length > base) { if(!list.lastElementChild) break; i = mdList(list.lastElementChild,lines,i,ctx); continue; }
  const item = document.createElement('li'); mdInline(item,match[3],ctx); list.append(item); i += 1;
  while(i < lines.length && /^\s{2,}\S/.test(lines[i]) && !MD_LIST.test(lines[i])) { item.append(document.createElement('br')); mdInline(item,lines[i].trim(),ctx); i += 1; }
 }
 parent.append(list);
 return i;
}
function mdFence(parent, lines, start) {
 const code = []; let i = start + 1;
 while(i < lines.length && !MD_FENCE.test(lines[i])) { code.push(lines[i]); i += 1; }
 const pre = document.createElement('pre'); pre.append(element('code','',code.join('\n'))); pre.tabIndex = 0;
 parent.append(pre);
 return i + 1;
}
function mdQuote(parent, lines, start, ctx) {
 const inner = []; let i = start;
 while(i < lines.length && MD_QUOTE.test(lines[i])) { inner.push(lines[i].replace(MD_QUOTE,'')); i += 1; }
 const quote = document.createElement('blockquote'); quote.className = 'md-quote';
 mdBlocks(quote,inner,ctx); parent.append(quote);
 return i;
}
function mdParagraph(parent, lines, start, ctx) {
 const chunk = []; let i = start;
 while(i < lines.length && lines[i].trim() && (i === start || !mdIsBlockStart(lines[i],lines[i + 1]))) { chunk.push(lines[i].trim()); i += 1; }
 const para = document.createElement('p'); mdLines(para,chunk,ctx); parent.append(para);
 return i;
}
function mdBlocks(parent, lines, ctx) {
 let i = 0;
 while(i < lines.length) {
  const line = lines[i]; const heading = MD_HEADING.exec(line);
  if(!line.trim()) i += 1;
  else if(MD_FENCE.test(line)) i = mdFence(parent,lines,i);
  else if(heading) { const node = document.createElement(heading[1].length <= 3 ? 'h3' : 'h4'); node.className = 'md-heading'; mdInline(node,heading[2],ctx); parent.append(node); i += 1; }
  else if(MD_RULE.test(line)) { parent.append(document.createElement('hr')); i += 1; }
  else if(MD_QUOTE.test(line)) i = mdQuote(parent,lines,i,ctx);
  else if(mdIsTable(line,lines[i + 1])) i = mdTable(parent,lines,i,ctx);
  else if(MD_LIST.test(line)) i = mdList(parent,lines,i,ctx);
  else i = mdParagraph(parent,lines,i,ctx);
 }
}
function renderMarkdown(target, value, ctx) {
 const holder = document.createDocumentFragment();
 mdBlocks(holder,value.split(/\r?\n/),ctx);
 target.replaceChildren(holder);
}
function plainInline(value) {
 return value.replace(MD_INLINE,(all, code, label, url, bold1, bold2, em1, em2) => {
  if(code !== undefined) return code;
  if(label !== undefined) return label;
  const inner = bold1 ?? bold2 ?? em1 ?? em2;
  return inner === undefined ? all : plainInline(inner);
 });
}
function plainLine(line) {
 if(MD_FENCE.test(line) || MD_RULE.test(line) || (MD_TABLE_SEP.test(line) && line.includes('|'))) return null;
 const heading = MD_HEADING.exec(line);
 if(heading) return plainInline(heading[2]);
 const body = line.replace(MD_QUOTE,'');
 return body.includes('|') && /^\s*\|/.test(body) ? mdCells(body).map(plainInline).join(' | ') : plainInline(body);
}
function markdownToPlain(value) {
 const out = []; let fenced = false;
 for(const line of value.split(/\r?\n/)) {
  if(MD_FENCE.test(line)) { fenced = !fenced; continue; }
  if(fenced) { out.push(line); continue; }
  const plain = plainLine(line);
  if(plain !== null) out.push(plain);
 }
 return out.join('\n').replace(/\n{3,}/g,'\n\n').trim();
}
function renderBody(item, message, sourceKey) {
 const value = String(message.text ?? '');
 if(message.role === 'user') { text(item.body,value); return; }
 const key = value + '|' + sourceKey + '|' + message.status;
 if(item.citeKey === key) return;
 item.citeKey = key;
 const numbers = new Set(Array.from(item.sources.querySelectorAll('a.source')).map(link => link.dataset.number).filter(Boolean));
 renderMarkdown(item.body,value,{item,numbers});
}
function firstSourceHref(sources) {
 for(const source of sources || []) { const href = typeof source.url === 'string' ? sourceURL(source.url) : null; if(href) return href; }
 return null;
}
function validSourceCount(sources) { return (sources || []).filter(source => typeof source.url === 'string' && sourceURL(source.url)).length; }
const COPY_LABEL = 'Copiar resposta';
function copyButton(item) {
 const button = element('button','secondary copy-btn',COPY_LABEL); button.type = 'button';
 const note = element('span','copy-note sr'); note.setAttribute('role','status');
 button.addEventListener('click',async () => {
  try { await navigator.clipboard.writeText(item.rawText); text(button,'\u2713 Copiado!'); text(note,'Copiado!'); }
  catch { text(button,'Não foi possível copiar'); text(note,'Não foi possível copiar. Selecione o texto da resposta e copie manualmente.'); }
  clearTimeout(item.noteTimer); item.noteTimer = setTimeout(() => { text(button,COPY_LABEL); text(note,''); },2000);
 });
 return [button,note];
}
function openButton(href, label) {
 const button = element('button','secondary',label); button.type = 'button';
 button.addEventListener('click',() => { window.open(href,'_blank','noopener,noreferrer'); });
 return button;
}
function setActions(item, message, isLast, next) {
 const done = message.role === 'assistant' && message.status === 'complete';
 item.rawText = done ? markdownToPlain(String(message.text ?? '')) : '';
 const count = done ? validSourceCount(message.sources) : 0;
 const href = done ? firstSourceHref(message.sources) : null;
 const key = done ? (href || '') + '|' + count : '';
 if(item.actionsKey !== key) {
  item.actionsKey = key;
  item.actions.replaceChildren();
  if(done) {
   item.actions.append(...copyButton(item));
   if(href) item.actions.append(openButton(href, count > 1 ? 'Abrir documento principal' : 'Abrir documento'));
  }
  item.actions.append(item.moreBtn);
 }
 const pag = message.pagination;
 const canMore = isLast && done && !next.busy && Boolean(next.canSend) && pag && pag.nextOffset != null;
 item.moreBtn.hidden = !canMore;
 if(canMore) {
  const lim = Number(pag.limit || 5);
  const shown = Number(pag.shownCount || 0);
  const maxSources = Number(pag.maxSources || 0);
  const start = shown + 1;
  const knownMax = maxSources >= start;
  const end = knownMax ? Math.min(shown + lim, maxSources) : shown + lim;
  const moreCount = Math.max(1, end - start + 1);
  const range = start >= end ? String(start) : start + '\u2013' + end;
  const where = '(' + range + (knownMax ? ' de até ' + maxSources : '') + ')';
  text(item.moreBtn, moreCount === 1 ? 'Ler o pr\u00f3ximo documento ' + where : 'Ler os pr\u00f3ximos ' + moreCount + ' documentos ' + where);
 }
 item.actions.hidden = !done;
}
let savedChatsKey = null;
function renderUserMentions(item, message) {
 const list = message.role === 'user' && Array.isArray(message.mentions) ? message.mentions : [];
 const key = JSON.stringify(list);
 if(item.mentionsKey === key) return;
 item.mentionsKey = key;
 item.userMentions.replaceChildren();
 item.userMentions.hidden = !list.length;
 for(const m of list) {
  if(!m || typeof m.name !== 'string' || !m.name.trim()) continue;
  const isFolder = m.entryType === 'folder' || m.kind === 'folder';
  const card = element('span', isFolder ? 'user-mention-card is-folder' : 'user-mention-card');
  card.title = m.name;
  card.append(sourceIcon(isFolder ? 'folder' : (m.kind || 'other')), element('span','user-mention-name',m.name));
  const tag = isFolder ? 'Pasta' : (typeof m.formatLabel === 'string' ? m.formatLabel.trim() : '');
  if(tag) card.append(element('span','user-mention-tag',tag));
  item.userMentions.append(card);
 }
}
function renderSavedChats(next) {
 const list = Array.isArray(next.savedChats) ? next.savedChats : [];
 const activeSaved = next.activeSavedId || '';
 const key = activeSaved + '|' + JSON.stringify(list);
 if(savedChatsKey === key) return;
 savedChatsKey = key;
 const section = $('saved-chats-section');
 const host = $('saved-chats-list');
 host.replaceChildren();
 section.hidden = !list.length;
 for(const chat of list) {
  const row = element('div','saved-row');
  const openBtn = element('button','saved-open');
  openBtn.type = 'button';
  openBtn.title = chat.title || 'Conversa salva';
  if(chat.id === activeSaved) openBtn.setAttribute('aria-current','true');
  openBtn.append(element('span','saved-title',chat.title || 'Conversa salva'));
  openBtn.addEventListener('click',async () => {
   if(state?.busy || mutation || clearing) return;
   if(await action('load',{chatId:chat.id})) { mentions = []; renderMentionChips(); closeMentionMenu(); pinned = true; }
   schedule(0);
  });
  const delBtn = element('button','saved-del','\u00d7');
  delBtn.type = 'button';
  delBtn.setAttribute('aria-label','Excluir conversa ' + (chat.title || 'salva'));
  delBtn.title = 'Excluir conversa salva';
  delBtn.addEventListener('click',async event => {
   event.stopPropagation();
   if(mutation || clearing) return;
   await action('delete',{chatId:chat.id});
   schedule(0);
  });
  row.append(openBtn, delBtn);
  host.append(row);
 }
}
function render(next) {
 const follow = pinned;
 state = next;
 const messages = Array.isArray(next.messages) ? next.messages : [];
 $('empty').hidden = messages.length > 0;
 $('empty-setup').hidden = Boolean(next.canSend);
 text($('empty-setup-text'), next.canSend ? '' : 'Termine a configuração para começar a perguntar.');
 const lastMessage = messages.length ? messages[messages.length - 1] : null;
 const lastId = lastMessage && lastMessage.role !== 'user' ? String(lastMessage.id) : null;
 const live = new Set(); lastAssistant = null;
 for(const message of messages) {
  const id = String(message.id); live.add(id);
  let item = nodes.get(id);
  if(!item) {
   const root = element('article','message'); const title = element('h2'); const userMentions = element('div','user-mentions'); userMentions.hidden = true; const body = element('div','message-text'); const status = element('p','message-state'); const thinking = element('div','thinking'); thinking.setAttribute('aria-hidden','true'); thinking.hidden = true; const dots = element('span','thinking-dots'); for(let i = 0; i < 3; i++) dots.append(element('span','thinking-dot')); const thinkingLabel = element('small','thinking-label'); thinking.append(dots,thinkingLabel); const sources = element('div','sources'); const coverage = element('p','coverage-warning'); coverage.hidden = true;
   const actions = element('div','actions'); actions.hidden = true; const moreBtn = element('button','secondary more-btn'); moreBtn.type = 'button'; moreBtn.hidden = true;
   moreBtn.addEventListener('click',async event => { event.stopPropagation(); if(moreBtn.disabled) return; awaitingTurn = true; const ok = await action('more',{messageId:id}); if(ok) pinned = true; else awaitingTurn = false; controls(); schedule(0); });
   actions.append(moreBtn); root.append(title,userMentions,thinking,body,status,sources,coverage,actions); item = {id,root,title,userMentions,mentionsKey:null,thinking,thinkingLabel,body,status,sources,coverage,actions,moreBtn,actionsKey:null,rawText:'',noteTimer:null,data:[],sourceKey:null,citeKey:null,coverageText:null}; nodes.set(id,item);
   root.addEventListener('click',event => { if(!root.classList.contains('assistant')) return; setActive(id); const link = event.target.closest?.('a.source'); const card = link && panelVisible() ? findCard(panelList,link.dataset.number) : null; if(card) flashCard(card); });
  }
  item.root.className = message.role === 'user' ? 'message user' : 'message assistant';
  text(item.title, message.role === 'user' ? 'Você' : 'Assistente');
  renderUserMentions(item, message);
  const waiting = message.role === 'assistant' && id === lastId && Boolean(next.busy) && next.phase !== 'cancelling' && !String(message.text ?? '').trim();
  item.thinking.hidden = !waiting;
  text(item.thinkingLabel, waiting ? (phases[next.phase] || 'Preparando resposta…') : '');
  const stateText = message.role === 'assistant' && !waiting ? (endings[message.status] || '') : '';
  text(item.status, stateText);
  item.status.hidden = !stateText;
  const shownSources = markCited(message);
  const sourceKey = JSON.stringify(shownSources);
  item.data = shownSources;
  if(message.role !== 'user') lastAssistant = id;
  if(item.sourceKey !== sourceKey) { renderSources(item.sources,shownSources); item.sourceKey = sourceKey; }
  // Markdown is rebuilt as DOM nodes (never HTML strings); unclosed markers stay plain text until closed.
  renderBody(item,message,sourceKey);
  setCoverage(item,message);
  setActions(item,message,id === lastId,next);
  if(item.root.parentNode !== $('messages')) $('messages').append(item.root);
 }
 for(const [id,item] of nodes) if(!live.has(id)) { item.root.remove(); nodes.delete(id); }
 if(!messages.length) activeId = null;
 syncPanel();
 renderSavedChats(next);
 const provider = next.provider || {};
 text($('provider'), (provider.label || 'Assistente') + (provider.version ? ' ' + String(provider.version) : ''));
 $('status').dataset.busy = String(Boolean(next.busy));
 text($('status'), next.busy ? (phases[next.phase] || 'Preparando resposta…') : provider.available === false ? (provider.message || 'O assistente não está disponível agora. Confira a configuração.') : !next.canSend ? (provider.message || 'Termine a configuração para começar a perguntar.') : 'Pronto para sua pergunta');
 if(next.error?.message) showError(next.error.message);
 controls();
 if(follow) scrollEnd();
}
function schedule(delay) { clearTimeout(timer); if(active && !document.hidden) timer = setTimeout(refresh,delay); }
async function refresh() {
 if(polling || !active || document.hidden) return;
 if(mutation) { schedule(600); return; }
 const requestedEpoch = epoch;
 polling = true;
 try {
  const response = await fetch('./status', {cache:'no-store',credentials:'same-origin'});
  if(!response.ok) throw new Error();
  const next = await response.json();
  if(!active || requestedEpoch !== epoch || mutation) return;
  awaitingTurn = false;
  render(next); failures = 0;
 } catch { failures += 1; text($('status'),'Reconectando…'); state = null; controls(); }
 finally { polling = false; schedule(failures ? Math.min(1200 * 2 ** (failures - 1),9600) : 600); }
}
const httpErrors = {409:'O assistente ainda está respondendo. Aguarde ou use o botão Interromper.',400:'Não entendemos essa pergunta. Reescreva e tente de novo.',422:'A pergunta deve ter entre 1 e 900 letras. Encurte ou complete o texto e envie de novo.',403:'Esta tela expirou. Feche e abra o Documenta Works de novo pelo atalho.'};
async function action(name, payload) {
 if(mutation) return false;
 mutation = true; epoch += 1; controls(); showError('');
 try {
  const response = await fetch('./' + name, {method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Documenta-Session':token},body:JSON.stringify(payload)});
  if(!response.ok) { showError(httpErrors[response.status] || 'Não foi possível concluir. Espere alguns instantes e tente de novo. Sua pergunta foi mantida.'); return false; }
  return true;
 } catch { showError('Não conseguimos falar com o Documenta Works neste computador. Verifique se ele está aberto e tente de novo. Sua pergunta foi mantida.'); return false; }
 finally { mutation = false; controls(); }
}
function closeMentionMenu() {
 clearTimeout(mentionTimer);
 mentionOpen = false;
 mentionItems = [];
 mentionIndex = 0;
 mentionAnchor = null;
 const menu = $('mention-menu');
 menu.hidden = true;
 menu.replaceChildren();
}
function renderMentionChips() {
 const host = $('mention-chips');
 host.replaceChildren();
 host.hidden = !mentions.length;
 for(const item of mentions) {
  const isFolder = item.entryType === 'folder' || item.kind === 'folder';
  const chip = element('span', isFolder ? 'mention-chip is-folder' : 'mention-chip');
  chip.title = (isFolder ? 'Pasta: ' : '') + item.name;
  chip.append(sourceIcon(isFolder ? 'folder' : (item.kind || 'other')), element('span','mention-chip-name',item.name));
  const remove = element('button','','\u00d7');
  remove.type = 'button';
  remove.setAttribute('aria-label','Remover ' + item.name);
  remove.addEventListener('click',() => { mentions = mentions.filter(m => !(m.id === item.id && m.entryType === item.entryType)); renderMentionChips(); controls(); input.focus(); });
  chip.append(remove);
  host.append(chip);
 }
}
function pickMention(item) {
 if(!item || !item.id) return;
 if(mentionAnchor) {
  const before = input.value.slice(0, mentionAnchor.start);
  const after = input.value.slice(mentionAnchor.end);
  const sep = before && !/\s$/.test(before) ? ' ' : '';
  const tail = after && !/^\s/.test(after) ? ' ' + after : after;
  input.value = (before + sep + tail).replace(/^ +/, '');
  const pos = (before + sep).replace(/^ +/, '').length;
  input.setSelectionRange(pos, pos);
 }
 const entryType = item.entryType === 'folder' || item.kind === 'folder' ? 'folder' : 'file';
 const sameTypeCount = mentions.filter(m => m.entryType === entryType).length;
 if(!mentions.some(m => m.id === item.id && m.entryType === entryType) && sameTypeCount < MAX_MENTIONS) {
  mentions.push({id:item.id, name:item.name, kind:entryType === 'folder' ? 'folder' : (item.kind || 'other'), entryType, formatLabel:entryType === 'folder' ? 'Pasta' : (item.formatLabel || '')});
  renderMentionChips();
 }
 closeMentionMenu();
 controls();
 input.focus();
}
function renderMentionMenu(query) {
 const menu = $('mention-menu');
 menu.replaceChildren();
 if(!mentionOpen) { menu.hidden = true; return; }
 const headText = mentionItems.length
  ? 'Mencionar pasta ou documento \u00b7 Enter seleciona \u00b7 Esc fecha'
  : 'Nenhuma pasta ou documento encontrado' + (query ? ' para "@' + query + '"' : '');
 menu.append(element('div','mention-head',headText));
 mentionItems.forEach((item, index) => {
  const isFolder = item.entryType === 'folder' || item.kind === 'folder';
  const btn = element('button', isFolder ? 'mention-opt is-folder' : 'mention-opt');
  btn.type = 'button';
  btn.setAttribute('role','option');
  btn.setAttribute('aria-selected',String(index === mentionIndex));
  const body = element('span','mention-opt-body');
  body.append(
   element('span','mention-opt-name',item.name),
   element('span','mention-opt-meta', isFolder ? (item.folder || 'Pasta') : [item.formatLabel,item.folder].filter(Boolean).join(' \u00b7 '))
  );
  btn.append(sourceIcon(isFolder ? 'folder' : (item.kind || 'other')), body);
  if(isFolder) btn.append(element('span','mention-opt-badge','Pasta'));
  btn.addEventListener('mousedown',event => event.preventDefault());
  btn.addEventListener('click',() => pickMention(item));
  menu.append(btn);
 });
 menu.hidden = false;
 const activeOpt = menu.querySelector('.mention-opt[aria-selected=true]');
 if(activeOpt) activeOpt.scrollIntoView({block:'nearest'});
}
function updateMentionTrigger() {
 if(!state?.canSend || input.disabled) { closeMentionMenu(); return; }
 const cursor = typeof input.selectionStart === 'number' ? input.selectionStart : input.value.length;
 const before = input.value.slice(0, cursor);
 const match = before.match(/(?:^|\s)@([^\n@]{0,60})$/);
 if(!match || match[1].split(/\s+/).filter(Boolean).length > 5) { closeMentionMenu(); return; }
 const query = match[1];
 const atPos = cursor - query.length - 1;
 mentionAnchor = {start:atPos, end:cursor};
 clearTimeout(mentionTimer);
 const seq = ++mentionSeq;
 mentionTimer = setTimeout(async () => {
  try {
   const response = await fetch('./documents?q=' + encodeURIComponent(query), {cache:'no-store',credentials:'same-origin'});
   if(!response.ok || seq !== mentionSeq) return;
   const data = await response.json();
   if(seq !== mentionSeq || !mentionAnchor) return;
   const selectedKeys = new Set(mentions.map(m => (m.entryType || 'file') + ':' + m.id));
   mentionItems = (Array.isArray(data.items) ? data.items : []).filter(item => !selectedKeys.has((item.entryType === 'folder' || item.kind === 'folder' ? 'folder' : 'file') + ':' + item.id));
   mentionIndex = 0;
   mentionOpen = true;
   renderMentionMenu(query);
  } catch { if(seq === mentionSeq) closeMentionMenu(); }
 }, 100);
}
function buildSendMessage(draft, selectedMentions) {
 const trimmed = draft.trim();
 if(!selectedMentions.length) return trimmed;
 if(trimmed) return trimmed.slice(0, 900);
 const hasFolders = selectedMentions.some(m => m.entryType === 'folder' || m.kind === 'folder');
 if(hasFolders) return (selectedMentions.length > 1 ? 'Resuma os documentos relacionados nestas pastas.' : 'Resuma os documentos relacionados nesta pasta.');
 return (selectedMentions.length > 1 ? 'Resuma estes documentos.' : 'Resuma este documento.');
}
$('form').addEventListener('submit',async event => {
 event.preventDefault();
 if($('send').disabled || composing) return;
 closeMentionMenu();
 const draft = input.value;
 const activeMentions = mentions.slice();
 const activeFiles = activeMentions.filter(m => m.entryType !== 'folder' && m.kind !== 'folder');
 const activeFolders = activeMentions.filter(m => m.entryType === 'folder' || m.kind === 'folder');
 awaitingTurn = true;
 let accepted;
 if(activeMentions.length) {
  const payload = {
   message:buildSendMessage(draft, activeMentions),
   mentions:activeMentions.map(m => ({id:m.id, name:m.name, kind:m.kind || 'other', entryType:m.entryType || 'file', formatLabel:m.formatLabel || ''})),
  };
  if(activeFiles.length) payload.fileIds = activeFiles.map(m => m.id);
  if(activeFolders.length) payload.folderIds = activeFolders.map(m => m.id);
  accepted = await action('send', payload);
 } else {
  accepted = await action('send',{message:draft.trim()});
 }
 if(accepted) { if(input.value === draft) input.value = ''; mentions = []; renderMentionChips(); pinned = true; input.focus(); }
 else awaitingTurn = false;
 controls(); schedule(0);
});
input.addEventListener('input',() => { controls(); updateMentionTrigger(); });
input.addEventListener('click',updateMentionTrigger);
document.addEventListener('click',event => { if(mentionOpen && !event.target.closest?.('.composer-wrap')) closeMentionMenu(); });
const themeButton = $('theme-toggle');
function applyTheme(theme){
 document.documentElement.setAttribute('data-theme',theme);
 const light = theme === 'light';
 themeButton.setAttribute('aria-label',light ? 'Usar tema escuro' : 'Usar tema claro');
 themeButton.setAttribute('aria-pressed',String(light));
 $('theme-label').textContent = light ? 'Tema escuro' : 'Tema claro';
}
themeButton.addEventListener('click',()=>{
 const next = document.documentElement.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
 applyTheme(next);
 try { localStorage.setItem('dw-theme',next); } catch { /* armazenamento bloqueado: o tema vale so nesta visita */ }
});
applyTheme(document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark');
input.addEventListener('compositionstart',()=>{composing = true;});
input.addEventListener('compositionend',()=>{composing = false;});
const touchLayout = window.matchMedia('(max-width:699px), (pointer:coarse)');
input.addEventListener('keydown',event=>{
 if(mentionOpen){
  if(event.key === 'ArrowDown' && mentionItems.length){event.preventDefault();mentionIndex = (mentionIndex + 1) % mentionItems.length;renderMentionMenu('');return;}
  if(event.key === 'ArrowUp' && mentionItems.length){event.preventDefault();mentionIndex = (mentionIndex - 1 + mentionItems.length) % mentionItems.length;renderMentionMenu('');return;}
  if((event.key === 'Enter' || event.key === 'Tab') && mentionItems.length){event.preventDefault();pickMention(mentionItems[mentionIndex]);return;}
  if(event.key === 'Escape'){event.preventDefault();closeMentionMenu();return;}
 }
 if(touchLayout.matches) return;
 if(event.key === 'Enter' && !event.shiftKey && !event.isComposing && !composing && event.keyCode !== 229){event.preventDefault(); if(!$('send').disabled) $('form').requestSubmit();}
});
for(const button of document.querySelectorAll('.suggestions button')) button.addEventListener('click',()=>{input.value = button.textContent.trim(); controls(); input.focus();});
$('cancel').addEventListener('click',async()=>{if($('cancel').disabled)return;await action('cancel',{});schedule(0);});
const UNDO_SECONDS = 5;
function showUndo() { text($('undo-text'), 'A conversa será apagada em ' + clearing.left + ' s'); $('undo').hidden = false; }
function stopUndo() { clearInterval(clearing.tick); clearing = null; $('undo').hidden = true; }
async function commitClear() {
 stopUndo(); controls();
 if(await action('clear',{})){showError('');mentions = [];renderMentionChips();closeMentionMenu();input.focus();pinned = true;}
 schedule(0);
}
function undoTick() { clearing.left -= 1; if(clearing.left <= 0) { commitClear(); return; } showUndo(); }
$('clear').addEventListener('click',()=>{if($('clear').disabled)return;clearing = {left:UNDO_SECONDS,tick:setInterval(undoTick,1000)};showUndo();controls();});
$('save-chat').addEventListener('click',async()=>{if($('save-chat').disabled)return;await action('save',{});schedule(0);});
$('undo-btn').addEventListener('click',()=>{if(!clearing)return;stopUndo();controls();input.focus();});
window.addEventListener('beforeunload',event=>{if(!navigator.userAgent.includes('Electron') && state?.hasUnsavedChanges){event.preventDefault();event.returnValue = '';}});
document.addEventListener('visibilitychange',()=>{clearTimeout(timer);if(!document.hidden)schedule(0);});
window.addEventListener('pagehide',()=>{active = false;clearTimeout(timer);});
window.addEventListener('pageshow',()=>{active = true;schedule(0);});
const SCOPE_NAMES = 3;
function scopeName(folder) {
 const name = String(folder?.name || '').trim();
 if(!name) return '';
 if(/^Pasta por (link|ID) · /.test(name)) return 'Pasta compartilhada (sem acesso ao nome)';
 return name.replace(/ \(pasta\)$/, '');
}
function scopeText(status) {
 const folders = Array.isArray(status.selectedFolders) ? status.selectedFolders.map(scopeName).filter(Boolean) : [];
 if(folders.length === 1) return 'Procurando em: ' + folders[0];
 if(folders.length) {
  const more = folders.length - SCOPE_NAMES;
  if(more <= 0 && folders.length === 2) return 'Procurando em: ' + folders[0] + ' e ' + folders[1];
  const shown = folders.slice(0,SCOPE_NAMES).join(', ');
  return 'Procurando em: ' + shown + (more > 0 ? ' e mais ' + more : '');
 }
 const scopeLabels = {all:'Todo o Google Drive',shared:'Compartilhados comigo',root:'Meu Drive'};
 if(status.savedScope && scopeLabels[status.savedScope]) return 'Procurando em: ' + scopeLabels[status.savedScope];
 return status.configured === true ? 'Procurando em: o que você escolheu na configuração' : '';
}
async function refreshScope() {
 try {
  const response = await fetch('../status',{cache:'no-store',credentials:'same-origin'});
  if(!response.ok) throw new Error();
  const message = scopeText(await response.json());
  text($('scope-text'),message); $('scope-line').hidden = !message;
 } catch { $('scope-line').hidden = true; }
}
refreshScope(); setInterval(refreshScope,30000);
const helpDialog = $('help-dialog');
$('help-open').addEventListener('click',() => { if(typeof helpDialog.showModal === 'function' && !helpDialog.open) helpDialog.showModal(); });
$('help-close').addEventListener('click',() => helpDialog.close());
helpDialog.addEventListener('close',() => $('help-open').focus());
const QUESTION_PREFIX = '#q=';
function applyHashQuestion() {
 if(!location.hash.startsWith(QUESTION_PREFIX)) return;
 let question = '';
 try { question = decodeURIComponent(location.hash.slice(QUESTION_PREFIX.length)).slice(0,900); } catch { question = ''; }
 history.replaceState(null,'',location.pathname + location.search);
 if(!question) return;
 input.value = question; input.focus(); controls();
}
applyHashQuestion();
controls();schedule(0);
</script>
</body>
</html>'''
