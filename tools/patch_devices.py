"""One-time patch: adds the device layer (Fold / Windows / iPad) to Thai Practice and Spanish Practice.
Run from the repo root. Safe to read; it asserts every anchor matches exactly once."""
import sys

APPS = {
    'thai-practice': dict(KEY='thaiPractice', LANG='th-TH', OFFLINE=True, LNAME='Thai'),
    'spanish-practice': dict(KEY='spanishPractice', LANG='es-MX', OFFLINE=False, LNAME='Spanish'),
}

CSS = r'''
      /* recognizer card (device versions) */
      .asr-card { margin: -6px 0 20px; padding: 14px 16px; background: var(--panel); border: 1px solid var(--line-soft); border-radius: 14px; font-size: 15.5px; line-height: 1.5; color: var(--ink-dim); }
      .asr-card .asr-head { display: flex; flex-wrap: wrap; gap: 6px 12px; align-items: baseline; }
      .asr-card .asr-head strong { color: var(--ink); font-size: 16px; }
      .asr-card .asr-now { font-weight: 600; color: var(--ink); }
      .asr-card .asr-row { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; margin-top: 10px; }
      .asr-card select { background: var(--panel-2); color: var(--ink); border: 1px solid var(--line); border-radius: 999px; padding: 8px 14px; font-family: inherit; font-size: 15px; min-height: 44px; max-width: 100%; }
      .asr-card progress { width: min(260px, 60vw); height: 12px; }
      .asr-card .asr-note { margin: 8px 0 0; font-size: 15px; }
      .asr-card .asr-links { margin-top: 8px; font-size: 14.5px; }
      .asr-card .asr-links a { color: var(--ink-dim); }
      .hf-tap-field label { display: flex; gap: 10px; align-items: center; font-size: 15.5px; cursor: pointer; }
      .hf-tap-field input { width: 22px; height: 22px; }
      .hf-tap-field small { display: block; color: var(--ink-mute); font-size: 14px; margin-top: 4px; }
      #btn-hf-tap { animation: hfTapPulse 1.4s ease-in-out infinite; }
      @keyframes hfTapPulse { 50% { transform: scale(1.03); } }
'''

CARD_HTML = r'''
            <!-- SPEECH RECOGNIZER — which listener this device version uses (filled in by script) -->
            <div class="asr-card" id="asr-card" aria-live="polite"></div>
'''

TAP_FIELD = r'''                <div class="hf-field hf-tap-field">
                  <label><input type="checkbox" id="hf-tap"> Tap to speak</label>
                  <small>Start each answer with a tap instead of automatically. Use it if listening stalls (most likely on iPad).</small>
                </div>
'''

TAP_BTN = r'''              <button class="hf-main-btn" type="button" id="btn-hf-tap" hidden>🎤 &nbsp;Tap, then speak<small>Your turn</small></button>
'''

DEVICE_JS = r'''
      /* ===== Device versions =====
         One code base, three tuned versions: "android" (Galaxy Z Fold), "windows" (PC) and "ipad".
         The build sets window.LP_DEVICE; the original links detect the device instead.
         - android: Google's online recognizer, one phrase per run and a fresh listener per phrase
           (Android ignores continuous listening); Thai Practice adds an offline Thai recognizer.
         - windows: Chrome's on-device speech packs when installed (works offline), online otherwise;
           in Edge, Microsoft's online recognizer.
         - ipad: Apple dictation through Safari; one phrase per run, fresh listener per phrase,
           no interim results, and a tap-to-speak fallback if Safari stops starting the mic. */
      var LP_DEV=(function(){ var d=window.LP_DEVICE||"auto", ua=navigator.userAgent||"";
        if(d!=="android"&&d!=="windows"&&d!=="ipad"){ d=/Android/i.test(ua)?"android":((/iPad|iPhone|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1))?"ipad":"windows"); }
        return d; })();
      var LP_DEV_NAME={android:"Fold (Android)",windows:"Windows PC",ipad:"iPad"}[LP_DEV];
      var LP_KEY="@@KEY@@", LP_LANG="@@LANG@@", LP_LNAME="@@LNAME@@";
      var LP_IS_EDGE=/Edg\//.test(navigator.userAgent||"");
      /* Chrome on-device speech packs (Windows version). ONDEV.local[lang] = the local pack tag in use. */
      var ONDEV={ ok:!!(SR && typeof SR.available==="function" && SR.prototype && ("processLocally" in SR.prototype)), local:{}, status:{}, busy:false };
      function ondevCands(lang){ return lang.indexOf("es")===0 ? [lang,"es-US","es-ES"] : [lang]; }
      function ondevCheck(lang){
        if(!ONDEV.ok) return Promise.resolve("unsupported");
        var c=ondevCands(lang), best=null, order={available:0,downloading:1,downloadable:2,unavailable:3};
        return c.reduce(function(p,tag){ return p.then(function(){ return SR.available({langs:[tag],processLocally:true}).then(function(s){
          if(best===null||order[s]<order[best.s]) best={s:s,tag:tag}; },function(){}); }); }, Promise.resolve()).then(function(){
          ONDEV.status[lang]=best?best.s:"unavailable"; ONDEV.tag=best?best.tag:null;
          if(best&&best.s==="available") ONDEV.local[lang]=best.tag; else delete ONDEV.local[lang];
          return ONDEV.status[lang]; });
      }
      function ondevInstall(lang){
        if(!ONDEV.ok||ONDEV.busy) return Promise.resolve(false);
        var tag=ONDEV.tag||lang; ONDEV.busy=true; ONDEV.status[lang]="downloading"; renderAsrCard();
        var p; try{ p=SR.install({langs:[tag],processLocally:true}); }catch(e){ p=Promise.reject(e); }
        return Promise.resolve(p).then(function(ok){ ONDEV.busy=false; return ondevCheck(lang).then(function(){ renderAsrCard(); return ok; }); },
          function(e){ ONDEV.busy=false; ONDEV.err=(e&&e.name==="NotAllowedError")?"Chrome blocked the download. Tap the button again.":"The download didn't start. Try again later."; return ondevCheck(lang).then(function(){ renderAsrCard(); return false; }); });
      }
      function ondevLocal(lang){ return ONDEV.local[lang]||null; }

      /* Offline recognizer (Thai Practice, Fold version): see ../vendor/offline-asr.js */
      var ASR_MODE_KEY=LP_KEY+".asrMode";
      var ASR={ ready:false, pct:-1, err:"", netFailAt:0, lastEngine:"" };
      function asrMode(){ var m=null; try{ m=localStorage.getItem(ASR_MODE_KEY); }catch(e){} return (m==="online"||m==="offline"||m==="auto")?m:"auto"; }
      function asrHasOffline(){ return !!window.OfflineASR && LP_LANG.indexOf("th")===0 && LP_DEV==="android"; }
      function asrUseOffline(lang){
        if(!asrHasOffline()||!ASR.ready||(lang||"").indexOf("th")!==0) return false;
        var m=asrMode(); if(m==="offline") return true; if(m==="online") return !SR;
        return !SR || navigator.onLine===false || (Date.now()-ASR.netFailAt<120000);
      }
      if(asrHasOffline()){ window.OfflineASR.isDownloaded().then(function(ok){ ASR.ready=ok; renderAsrCard(); }); }
      window.addEventListener("online",function(){ ASR.netFailAt=0; renderAsrCard(); });
      window.addEventListener("offline",function(){ renderAsrCard(); });
      function fmtMB(b){ return Math.round(b/1048576)+" MB"; }
      function renderAsrCard(){
        var el=document.getElementById("asr-card"); if(!el) return;
        var h='<div class="asr-head"><strong>Listening</strong><span>'+LP_DEV_NAME+' version</span></div>';
        var now="";
        if(LP_DEV==="android"){
          var off=asrUseOffline(LP_LANG);
          now=off?"Offline, on this phone (no internet needed)":(navigator.onLine===false?"No internet: online listening won't work":"Online, Google's recognizer");
          h+='<div class="asr-note">Now using: <span class="asr-now">'+now+'</span></div>';
          if(asrHasOffline()){
            var m=asrMode();
            h+='<div class="asr-row"><label for="asr-mode">Recognizer</label><select id="asr-mode">'
              +'<option value="auto"'+(m==="auto"?" selected":"")+'>Auto: online, offline when there\'s no signal</option>'
              +'<option value="online"'+(m==="online"?" selected":"")+'>Online only</option>'
              +'<option value="offline"'+(m==="offline"?" selected":"")+'>Offline only</option></select></div>';
            if(ASR.pct>=0&&ASR.pct<100) h+='<div class="asr-row">Downloading offline Thai: '+ASR.pct+'% <progress max="100" value="'+ASR.pct+'"></progress></div>';
            else if(ASR.ready) h+='<div class="asr-row">Offline Thai pack: <strong>ready</strong> ('+fmtMB(window.OfflineASR.totalBytes)+') <button class="btn btn-ghost btn-small" type="button" id="asr-off-rm">Remove</button></div>';
            else h+='<div class="asr-row">Offline Thai pack: not downloaded <button class="btn btn-amber btn-small" type="button" id="asr-off-dl">Download ('+fmtMB(window.OfflineASR.totalBytes)+')</button></div>'
              +'<p class="asr-note">Download it on Wi-Fi before the trip. Offline answers take a second or two longer. English answers (Thai-first flash cards) still need internet.</p>';
            if(ASR.err) h+='<p class="asr-note"><strong>'+ASR.err+'</strong></p>';
          } else {
            h+='<p class="asr-note">Needs an internet connection.</p>';
          }
        } else if(LP_DEV==="windows"){
          var st=ONDEV.status[LP_LANG], loc=ondevLocal(LP_LANG);
          if(!ONDEV.ok){
            now=LP_IS_EDGE?"Online, Microsoft's recognizer (Edge)":"Online";
            h+='<div class="asr-note">Now using: <span class="asr-now">'+now+'</span></div>';
            h+='<p class="asr-note">For offline '+LP_LNAME+' listening on this PC, open this version in <strong>Chrome</strong> and install it from there (⋮ menu, then Cast, save and share, then Install page as app).</p>';
          } else {
            now=loc?"On this PC, Chrome's offline "+LP_LNAME+" pack":"Online, Google's recognizer";
            h+='<div class="asr-note">Now using: <span class="asr-now">'+now+'</span></div>';
            if(st==="downloadable") h+='<div class="asr-row">Chrome offline '+LP_LNAME+' pack: not installed <button class="btn btn-amber btn-small" type="button" id="asr-ondev-dl">Download</button></div>';
            else if(st==="downloading") h+='<div class="asr-row">Chrome offline '+LP_LNAME+' pack: downloading… (this can take a few minutes)</div>';
            else if(st==="available") h+='<div class="asr-row">Chrome offline '+LP_LNAME+' pack: <strong>installed</strong>'+(ONDEV.tag&&ONDEV.tag!==LP_LANG?' ('+ONDEV.tag+')':'')+'</div>';
            else if(st==="unavailable") h+='<p class="asr-note">Chrome has no offline '+LP_LNAME+' pack for this PC, so it listens online.</p>';
            if(ONDEV.err) h+='<p class="asr-note"><strong>'+ONDEV.err+'</strong></p>';
          }
        } else {
          h+='<div class="asr-note">Now using: <span class="asr-now">Apple dictation through Safari (needs internet)</span></div>';
          h+='<p class="asr-note">If the microphone never starts, check Settings, then General, then Keyboard: turn on <strong>Enable Dictation</strong> and add the '+LP_LNAME+' keyboard. If listening stalls in Hands-Free, tick <strong>Tap to speak</strong>. If it doesn\'t work from the Home Screen icon, use this page in a normal Safari tab.</p>';
        }
        var app=(location.pathname.match(/\/([^\/]+-practice)\//)||[])[1]||"";
        if(app){ var root=location.pathname.slice(0,location.pathname.indexOf("/"+app+"/")).replace(/\/(android|windows|ipad)$/,"");
          var links=["android","windows","ipad"].filter(function(d){ return d!==LP_DEV; }).map(function(d){ return '<a href="'+root+'/'+d+'/'+app+'/">'+{android:"Fold",windows:"Windows",ipad:"iPad"}[d]+' version</a>'; });
          h+='<div class="asr-links">Other versions: '+links.join(" · ")+'</div>'; }
        el.innerHTML=h;
        var sel=document.getElementById("asr-mode"); if(sel) sel.onchange=function(){ try{ localStorage.setItem(ASR_MODE_KEY,sel.value); }catch(e){} renderAsrCard(); };
        var dl=document.getElementById("asr-off-dl"); if(dl) dl.onclick=function(){ asrDownload(); };
        var rm=document.getElementById("asr-off-rm"); if(rm) rm.onclick=function(){ window.OfflineASR.remove().then(function(){ ASR.ready=false; renderAsrCard(); }); };
        var od=document.getElementById("asr-ondev-dl"); if(od) od.onclick=function(){ ONDEV.err=""; ondevInstall(LP_LANG); };
      }
      function asrDownload(){
        ASR.err=""; ASR.pct=0; renderAsrCard(); var lastPaint=0;
        window.OfflineASR.download(function(f){ var p=Math.floor(f*100); if(p!==ASR.pct&&Date.now()-lastPaint>250){ ASR.pct=p; lastPaint=Date.now(); renderAsrCard(); } })
          .then(function(){ ASR.pct=100; ASR.ready=true; mlog("offline Thai pack downloaded"); renderAsrCard(); window.OfflineASR.load().catch(function(){}); },
                function(e){ ASR.pct=-1; ASR.err="Download stopped ("+((e&&e.message)||"error")+"). Check the connection and tap Download again; it picks up where it left off."; renderAsrCard(); });
      }
      if(LP_DEV==="windows"&&ONDEV.ok){ ondevCheck(LP_LANG).then(renderAsrCard); }
      setTimeout(renderAsrCard,0);
'''

OFFLINE_JS = r'''
      /* ===== Offline listening (Fold version of Thai Practice) =====
         Mic -> 16 kHz audio -> simple voice-activity detection (start after ~60 ms of voice, end after
         ~0.9 s of quiet) -> OfflineASR.recognize() -> the same scoring as online. The mic stays open
         between answers in a session and is released after 20 s unused. */
      var OFFMIC={ stream:null, ctx:null, src:null, node:null, onChunk:null, releaseT:0 };
      function offMicOpen(){
        clearTimeout(OFFMIC.releaseT);
        if(OFFMIC.stream&&OFFMIC.stream.active&&OFFMIC.ctx&&OFFMIC.ctx.state!=="closed"){ try{ OFFMIC.ctx.resume(); }catch(e){} return Promise.resolve(); }
        if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia) return Promise.reject(new Error("unsupported"));
        return navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true}}).then(function(st){
          OFFMIC.stream=st; var AC=window.AudioContext||window.webkitAudioContext, ctx;
          try{ ctx=new AC({sampleRate:16000}); }catch(e){ ctx=new AC(); }
          OFFMIC.ctx=ctx; OFFMIC.src=ctx.createMediaStreamSource(st);
          var node=ctx.createScriptProcessor(2048,1,1);
          node.onaudioprocess=function(ev){ if(OFFMIC.onChunk) OFFMIC.onChunk(ev.inputBuffer.getChannelData(0), ctx.sampleRate); };
          OFFMIC.src.connect(node); node.connect(ctx.destination); OFFMIC.node=node;
          try{ ctx.resume(); }catch(e){}
          mlog("offline mic open ("+ctx.sampleRate+" Hz)");
        });
      }
      function offMicRelease(later){
        clearTimeout(OFFMIC.releaseT);
        var go=function(){ OFFMIC.onChunk=null; try{ OFFMIC.node&&OFFMIC.node.disconnect(); OFFMIC.src&&OFFMIC.src.disconnect(); }catch(e){}
          try{ OFFMIC.stream&&OFFMIC.stream.getTracks().forEach(function(t){ t.stop(); }); }catch(e){} try{ OFFMIC.ctx&&OFFMIC.ctx.close(); }catch(e){}
          OFFMIC.stream=OFFMIC.ctx=OFFMIC.src=OFFMIC.node=null; };
        if(later) OFFMIC.releaseT=setTimeout(go,20000); else go();
      }
      document.addEventListener("visibilitychange",function(){ if(document.hidden&&OFFMIC.stream&&!listening) offMicRelease(false); });
      function to16k(buf, sr){
        if(sr===16000) return new Float32Array(buf);
        var n=Math.floor(buf.length*16000/sr), out=new Float32Array(n), r=sr/16000;
        for(var i=0;i<n;i++){ var p=i*r, k=Math.floor(p), f=p-k; out[i]=buf[k]*(1-f)+(k+1<buf.length?buf[k+1]:buf[k])*f; }
        return out;
      }
      function offlineListenOnce(target, opts, scoreFn){
        listening=true; ASR.lastEngine="offline";
        var finished=false, speech=false, pre=[], frames=[], voiced=0, quietSamples=0, total=0, heardSamples=0, noise=0.003, carry=new Float32Array(0);
        var BLOCK=320, IGNORE=16000*0.25, MAXLEN=16000*12, WINDOW=16000*30, END_QUIET=16000*0.9;
        function done(err, text){
          if(finished) return; finished=true; OFFMIC.onChunk=null; listening=false; activeStop=null; offMicRelease(true);
          var w=null; if(opts.onEnd) opts.onEnd();
          if(err){ if(opts.onError) opts.onError(err); return; }
          if(opts.onResult) opts.onResult(text, target?scoreFn(text,target):50, 0.9);
        }
        function endUtterance(){
          OFFMIC.onChunk=null;
          if(!speech){ mlog("offline: no speech heard","normal"); done("no-speech"); return; }
          var n=frames.reduce(function(a,f){ return a+f.length; },0), audio=new Float32Array(n), o=0;
          frames.forEach(function(f){ audio.set(f,o); o+=f.length; });
          if(opts.onInterim) opts.onInterim("… (checking offline)");
          var t0=Date.now();
          window.OfflineASR.recognize(audio).then(function(txt){
            mlog("offline: heard words in "+((Date.now()-t0)/1000).toFixed(1)+" s","heard"); done(null, txt||"");
          }, function(e){ mlog("offline recognizer failed: "+((e&&e.message)||e),"problem"); done("error"); });
        }
        activeStop=function(){ if(!finished) endUtterance(); };
        if(opts.onStart) opts.onStart();
        offMicOpen().then(function(){
          mlog("listening (offline, on this phone)");
          window.OfflineASR.load().catch(function(){});
          OFFMIC.onChunk=function(buf, sr){
            if(finished) return;
            var x=to16k(buf, sr), all;
            if(carry.length){ all=new Float32Array(carry.length+x.length); all.set(carry); all.set(x,carry.length); } else all=x;
            var o=0;
            for(; o+BLOCK<=all.length; o+=BLOCK){
              var blk=all.subarray(o,o+BLOCK), e=0; for(var i=0;i<BLOCK;i++) e+=blk[i]*blk[i];
              var rms=Math.sqrt(e/BLOCK); total+=BLOCK;
              if(total<IGNORE) continue;               // skip the tail of the beep
              var copy=new Float32Array(blk);
              if(!speech){
                if(rms<noise*2) noise=noise*0.95+rms*0.05;
                pre.push(copy); if(pre.length>15) pre.shift();
                voiced=(rms>Math.max(0.012,noise*3.5))?voiced+1:0;
                if(voiced>=3){ speech=true; frames=pre.slice(); pre=[]; quietSamples=0; if(opts.onInterim) opts.onInterim("…"); }
                else if(total>WINDOW){ endUtterance(); return; }
              } else {
                frames.push(copy); heardSamples+=BLOCK;
                if(rms>Math.max(0.01,noise*2.5)) quietSamples=0; else quietSamples+=BLOCK;
                if(quietSamples>=END_QUIET||heardSamples>=MAXLEN){ endUtterance(); return; }
              }
            }
            carry=all.slice(o);
          };
        }, function(e){
          mlog("offline mic failed: "+((e&&e.name)||e),"problem");
          done((e&&(e.name==="NotAllowedError"||e.name==="SecurityError"))?"not-allowed":"error");
        });
      }
'''

HF_TAP_JS = r'''
      /* Tap to speak (Hands-Free): wait for a tap before each answer. Turned on by the checkbox,
         or automatically on iPad when Safari stops starting the mic on its own. */
      var hfTap={ on:false };
      try{ hfTap.on=localStorage.getItem(LP_KEY+".hfTap")==="1"; }catch(e){}
      window.__hfTapSet=function(on, auto){ hfTap.on=!!on; try{ localStorage.setItem(LP_KEY+".hfTap", on?"1":"0"); }catch(e){} var cb=document.getElementById("hf-tap"); if(cb) cb.checked=!!on; if(auto){ var h=document.getElementById("hf-heard"); if(h) h.textContent="Safari stopped starting the mic on its own, so Tap to speak is now on: tap the big button when it's your turn."; } };
      (function(){ var cb=document.getElementById("hf-tap"); if(cb){ cb.checked=hfTap.on; cb.addEventListener("change",function(){ window.__hfTapSet(cb.checked,false); }); } })();
      function hfWaitTap(){
        return new Promise(function(resolve){
          var b=document.getElementById("btn-hf-tap"); if(!b){ resolve(true); return; }
          b.hidden=false; try{ b.scrollIntoView({block:"nearest"}); }catch(e){}
          hfSetStatus("Your turn: tap, then speak","is-listening");
          var iv=setInterval(function(){ if(!hfActive){ fin(false); } },250);
          function fin(ok){ clearInterval(iv); b.hidden=true; b.onclick=null; resolve(ok); }
          b.onclick=function(){ fin(true); };
        });
      }
      function hfListenOnce(targetTh, lang){
        if(!hfTap.on) return hfListenOnceInner(targetTh, lang);
        return hfWaitTap().then(function(ok){ return ok?hfListenOnceInner(targetTh, lang):{error:"stopped"}; });
      }
'''

def patch(app, cfg):
    p = f'{app}/index.html'
    s = open(p, encoding='utf8').read()
    def rep(a, b, n=1):
        nonlocal s
        c = s.count(a)
        assert c == n, (app, c, a[:100])
        s = s.replace(a, b)
    sub = lambda t: t.replace('@@KEY@@', cfg['KEY']).replace('@@LANG@@', cfg['LANG']).replace('@@LNAME@@', cfg['LNAME'])
    # CSS
    rep('      .voice-settings #tts-voice, .voice-settings #tts-en-voice { max-width: min(300px, 56vw); }\n',
        '      .voice-settings #tts-voice, .voice-settings #tts-en-voice { max-width: min(300px, 56vw); }\n' + CSS)
    # recognizer card under the voice settings
    rep('            <!-- PHRASE PANEL -->', CARD_HTML.lstrip('\n') + '\n            <!-- PHRASE PANEL -->')
    # tap-to-speak checkbox (after the Order field) and the big tap button (before Stop)
    i = s.index('<select id="hf-order">'); j = s.index('</div>', s.index('</select>', i)) + len('</div>\n')
    s = s[:j] + TAP_FIELD + s[j:]
    rep('              <button class="hf-stop-btn" type="button" id="btn-hf-stop" hidden>', TAP_BTN + '              <button class="hf-stop-btn" type="button" id="btn-hf-stop" hidden>')
    # device layer after the SR line
    rep('      var SR = window.SpeechRecognition || window.webkitSpeechRecognition;\n',
        '      var SR = window.SpeechRecognition || window.webkitSpeechRecognition;\n' + sub(DEVICE_JS) + (OFFLINE_JS if cfg['OFFLINE'] else ''))
    # recognizer engine: fresh listener + one phrase per run on Fold and iPad
    rep('        android:/Android/i.test(navigator.userAgent||""),\n        single:/Android/i.test(navigator.userAgent||""),',
        '        android:(LP_DEV!=="windows"), /* fresh listener for every new phrase (Fold and iPad) */\n        single:(LP_DEV!=="windows"),')
    rep('if(this.rec && this.rec.__used){ mlog("new phrase: fresh listener"); this.discard(); }',
        'if(this.rec && this.rec.__used){ mlog("new phrase: fresh listener"); this.discard(); }')
    rep('          try{ r.lang=lang||sink.pendingLang||"%s"; r.interimResults=true; r.maxAlternatives=3; r.continuous=!this.single; }catch(e){}\n          mlog("listening ("+(this.single?"one phrase":"continuous")+")");' % cfg['LANG'],
        '          var useLang=lang||sink.pendingLang||"%s", loc=ondevLocal(useLang);\n'
        '          try{ if("processLocally" in r) r.processLocally=!!loc; }catch(e){}\n'
        '          try{ r.lang=loc||useLang; r.interimResults=(LP_DEV!=="ipad"); r.maxAlternatives=3; r.continuous=!this.single; }catch(e){}\n'
        '          ASR.lastEngine=loc?"on-device":"online";\n'
        '          mlog("listening ("+(this.single?"one phrase":"continuous")+(loc?", on this device":", online")+")");' % cfg['LANG'])
    # iPad: after two deaf listens, switch Hands-Free to tap to speak
    rep('noteDeaf:function(){ this.deafCount++;',
        'noteDeaf:function(){ this.deafCount++; if(LP_DEV==="ipad" && this.deafCount>=2 && window.__hfTapSet && typeof hfActive!=="undefined" && hfActive && !hfTap.on){ window.__hfTapSet(true,true); mlog("switched Hands-Free to tap to speak (iPad)","fix"); }')
    # listenOnce: route to the offline recognizer when it should be used
    rep('        var scoreFn=(listenLang.indexOf("en")===0)?scoreForEnglish:scoreFor;\n        if(!SR){ if(opts.onError) opts.onError("unsupported"); return; }',
        '        var scoreFn=(listenLang.indexOf("en")===0)?scoreForEnglish:scoreFor;\n'
        + ('        if(asrUseOffline(listenLang) && !listening){ offlineListenOnce(target, opts, scoreFn); return; }\n        if(OFFMIC.stream && !listening) offMicRelease(false); /* give the mic back to the online recognizer */\n' if cfg['OFFLINE'] else '')
        + '        if(!SR){ if(opts.onError) opts.onError("unsupported"); return; }')
    rep('          if(errCode){ if(opts.onError) opts.onError(errCode); return; }',
        '          if(errCode==="network"){ ASR.netFailAt=Date.now(); setTimeout(renderAsrCard,0); }\n          if(errCode){ if(opts.onError) opts.onError(errCode); return; }')
    # Hands-Free: tap to speak wrapper
    rep('      function hfListenOnce(targetTh, lang){', HF_TAP_JS + '      function hfListenOnceInner(targetTh, lang){')
    # Thai: load the offline recognizer script (small; the model itself downloads only on request)
    if cfg['OFFLINE']:
        rep('    <link rel="manifest" href="manifest.webmanifest">', '    <link rel="manifest" href="manifest.webmanifest">\n    <script src="../vendor/offline-asr.js"></script>')
    open(p, 'w', encoding='utf8').write(s)
    print(app, 'patched')

for app, cfg in APPS.items():
    patch(app, cfg)
