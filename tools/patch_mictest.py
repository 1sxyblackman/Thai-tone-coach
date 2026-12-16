"""Adds a two-step "Test microphone" check next to "Test voice" in Thai Practice and Spanish Practice.
Step 1: does the microphone pick up sound (live level bar, 5 s).  Step 2: does the recognizer understand
a short phrase (uses the same listener as practice: online, Chrome's offline pack, or the offline Thai model)."""

APPS = {
    'thai-practice': dict(PHRASE='สวัสดีครับ', ROMAN='sà-wàt-dee khráp', LANGNAME='Thai'),
    'spanish-practice': dict(PHRASE='Hola, buenos días', ROMAN='', LANGNAME='Spanish'),
}

CSS = r'''
      /* microphone test */
      .mic-test { margin: -6px 0 20px; padding: 14px 16px; background: var(--panel); border: 1px solid var(--line); border-radius: 14px; font-size: 15.5px; line-height: 1.5; color: var(--ink-dim); }
      .mic-test .mt-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 6px; }
      .mic-test .mt-head strong { color: var(--ink); font-size: 17px; }
      .mic-test .mt-step { display: grid; grid-template-columns: 34px 1fr; gap: 10px; padding: 12px 0; border-top: 1px solid var(--line-soft); }
      .mic-test .mt-num { width: 30px; height: 30px; border-radius: 50%; background: var(--panel-2); border: 1px solid var(--line); color: var(--ink); display: grid; place-items: center; font-weight: 700; }
      .mic-test .mt-title { color: var(--ink); font-weight: 600; font-size: 16px; }
      .mic-test .mt-how { margin: 4px 0 10px; }
      .mic-test .mt-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
      .mic-test .mt-meter { flex: 1 1 180px; height: 18px; border-radius: 9px; background: var(--panel-2); border: 1px solid var(--line); overflow: hidden; min-width: 140px; }
      .mic-test .mt-bar { height: 100%; width: 0; background: linear-gradient(90deg, #4ade80, #facc15 70%, #f87171); transition: width .08s linear; }
      .mic-test .mt-time { font-variant-numeric: tabular-nums; min-width: 34px; color: var(--ink); }
      .mic-test .mt-result { margin-top: 10px; padding: 10px 12px; border-radius: 10px; display: none; }
      .mic-test .mt-result.is-live, .mic-test .mt-result.is-good, .mic-test .mt-result.is-warn, .mic-test .mt-result.is-bad { display: block; }
      .mic-test .mt-result.is-live { background: rgba(96,165,250,.12); border: 1px solid rgba(96,165,250,.45); color: var(--ink); }
      .mic-test .mt-result.is-good { background: rgba(74,222,128,.12); border: 1px solid rgba(74,222,128,.5); color: var(--ink); }
      .mic-test .mt-result.is-warn { background: rgba(250,204,21,.12); border: 1px solid rgba(250,204,21,.5); color: var(--ink); }
      .mic-test .mt-result.is-bad { background: rgba(248,113,113,.12); border: 1px solid rgba(248,113,113,.55); color: var(--ink); }
      .mic-test .mt-phrase { font-size: 22px; color: var(--ink); font-weight: 700; }
'''

BUTTON = '''              <button class="btn btn-ghost btn-small" type="button" id="mt-btn">🎤 &nbsp;Test microphone</button>
'''

PANEL = r'''
            <!-- MICROPHONE TEST — step 1: does the mic hear you; step 2: does the listener understand you -->
            <div class="mic-test" id="mic-test" hidden>
              <div class="mt-head"><strong>Test the microphone</strong><button class="btn btn-ghost btn-small" type="button" id="mt-close">Close</button></div>
              <div class="mt-step"><div class="mt-num">1</div><div>
                <div class="mt-title">Does the microphone hear you?</div>
                <p class="mt-how">Tap <strong>Start</strong>, then count out loud from one to five in your normal voice. The bar should jump each time you speak.</p>
                <div class="mt-row"><button class="btn btn-amber btn-small" type="button" id="mt-1-go">Start</button><div class="mt-meter" aria-hidden="true"><div class="mt-bar" id="mt-bar"></div></div><span class="mt-time" id="mt-time"></span></div>
                <div class="mt-result" id="mt-1-res" role="status"></div>
              </div></div>
              <div class="mt-step"><div class="mt-num">2</div><div>
                <div class="mt-title">Does it understand you?</div>
                <p class="mt-how">Tap <strong>Start</strong>, wait for the beep, then say <span class="mt-phrase" lang="@@LC@@">@@PHRASE@@</span>@@ROMANHTML@@. This uses the same listener as your practice.</p>
                <div class="mt-row"><button class="btn btn-amber btn-small" type="button" id="mt-2-go">Start</button><button class="btn btn-ghost btn-small" type="button" id="mt-2-hear">▶ &nbsp;Hear it first</button></div>
                <div class="mt-result" id="mt-2-res" role="status"></div>
              </div></div>
            </div>
'''

JS = r'''
      /* ===== Test microphone =====
         Step 1 opens the mic for 5 s and shows a live level bar (is any sound getting through, and how loud).
         Step 2 runs one real listen with the practice listener and reports what it heard and which listener. */
      var MT={ phrase:"@@PHRASE@@", stream:null, ctx:null, raf:0, busy:false };
      function mtEsc(s){ return String(s).replace(/[&<>"']/g,function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
      function mtSet(id, html, cls){ var e=document.getElementById(id); if(e){ e.innerHTML=html; e.className="mt-result "+(cls||""); } }
      function mtRelease(){ cancelAnimationFrame(MT.raf); try{ MT.stream&&MT.stream.getTracks().forEach(function(t){ t.stop(); }); }catch(e){} try{ MT.ctx&&MT.ctx.close(); }catch(e){} MT.stream=MT.ctx=null; var b=document.getElementById("mt-bar"); if(b) b.style.width="0%"; var t=document.getElementById("mt-time"); if(t) t.textContent=""; }
      function mtBlockedHelp(){
        if(LP_DEV==="ipad") return "On the iPad: open Settings, scroll down to <strong>Safari</strong>, tap <strong>Microphone</strong> and choose <strong>Ask</strong> or <strong>Allow</strong>. Then reload this page.";
        if(LP_DEV==="android") return "On the Fold: in Chrome, tap the icon to the left of the web address, then <strong>Permissions</strong>, and turn on <strong>Microphone</strong>. If you use the installed app, change it once in Chrome, then reopen the app.";
        return "On the PC: click the icon to the left of the web address (in an app window, the ⋯ menu, then App info) and set <strong>Microphone</strong> to <strong>Allow</strong>. Also check Windows Settings, then Privacy &amp; security, then Microphone.";
      }
      function mtBusyListening(id){ if(typeof listening!=="undefined" && listening){ mtSet(id,"Listening is already running somewhere in the app (for example Hands-Free). Stop it first, then try again.","is-warn"); return true; } return false; }
      function mtStep1(){
        if(MT.busy||mtBusyListening("mt-1-res")) return;
        if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia){ mtSet("mt-1-res","✗ <strong>This browser can't use the microphone here.</strong> "+(LP_DEV==="ipad"?"Use Safari.":"Use Chrome or Edge."),"is-bad"); return; }
        if(typeof OFFMIC!=="undefined" && OFFMIC.stream && typeof offMicRelease==="function") offMicRelease(false);
        MT.busy=true; mtSet("mt-1-res","Asking for the microphone… If a box pops up, choose <strong>Allow</strong>.","is-live");
        navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:true}}).then(function(st){
          MT.stream=st; var AC=window.AudioContext||window.webkitAudioContext, ctx=new AC(); MT.ctx=ctx; try{ ctx.resume(); }catch(e){}
          var src=ctx.createMediaStreamSource(st), an=ctx.createAnalyser(); an.fftSize=2048; src.connect(an);
          var buf=new Float32Array(an.fftSize), peak=0, loudMs=0, t0=performance.now(), last=t0, DUR=5000, bar=document.getElementById("mt-bar"), tm=document.getElementById("mt-time");
          mtSet("mt-1-res","<strong>Now count out loud: one, two, three, four, five.</strong>","is-live");
          mlog("mic test: microphone open");
          (function tick(){
            var now=performance.now(), e=0; an.getFloatTimeDomainData(buf);
            for(var i=0;i<buf.length;i++) e+=buf[i]*buf[i];
            var rms=Math.sqrt(e/buf.length); if(rms>peak) peak=rms; if(rms>0.02) loudMs+=now-last; last=now;
            if(bar) bar.style.width=Math.round(Math.sqrt(Math.min(1,rms/0.15))*100)+"%";
            if(tm) tm.textContent=Math.max(0,Math.ceil((DUR-(now-t0))/1000))+" s";
            if(now-t0<DUR){ MT.raf=requestAnimationFrame(tick); return; }
            mtRelease(); MT.busy=false;
            var pct=Math.round(Math.sqrt(Math.min(1,peak/0.15))*100);
            if(peak<0.004){ mtSet("mt-1-res","✗ <strong>No sound came through.</strong> Make sure the mic isn't muted or covered, and that no call or other app is using it. Then tap Start again.","is-bad"); mlog("mic test: no sound came through","problem"); }
            else if(peak<0.02||loudMs<250){ mtSet("mt-1-res","⚠ <strong>Very quiet.</strong> The microphone works, but it barely hears you (loudest "+pct+"%). Hold the device closer or speak a little louder, then try again.","is-warn"); mlog("mic test: microphone works but very quiet ("+pct+"%)","normal"); }
            else { mtSet("mt-1-res","✓ <strong>The microphone hears you.</strong> Loudest: "+pct+"%. Now try step 2.","is-good"); mlog("mic test: microphone hears you ("+pct+"%)","heard"); }
          })();
        }, function(err){
          MT.busy=false; var n=(err&&err.name)||"";
          if(n==="NotAllowedError"||n==="SecurityError"){ mtSet("mt-1-res","✗ <strong>The microphone is blocked for this app.</strong> "+mtBlockedHelp(),"is-bad"); }
          else if(n==="NotFoundError"||n==="OverconstrainedError"){ mtSet("mt-1-res","✗ <strong>No microphone was found.</strong> Plug in or turn on a microphone or headset, then try again.","is-bad"); }
          else if(n==="NotReadableError"||n==="AbortError"){ mtSet("mt-1-res","✗ <strong>Another app is using the microphone.</strong> End any call or recording app, then try again.","is-bad"); }
          else { mtSet("mt-1-res","✗ <strong>The microphone didn't start</strong> ("+mtEsc(n||"unknown error")+"). Try again, or restart the app.","is-bad"); }
          mlog("mic test: microphone failed ("+(n||"error")+")","problem");
        });
      }
      function mtStep2(){
        if(MT.busy||mtBusyListening("mt-2-res")) return;
        mtRelease(); MT.busy=true;
        mtSet("mt-2-res","Wait for the beep…","is-live");
        var go=function(){ listenOnce(MT.phrase, { lang: LP_LANG,
          onStart:function(){ mtSet("mt-2-res","<strong>Say it now:</strong> <span class=\"mt-phrase\">"+mtEsc(MT.phrase)+"</span>. It stops on its own when you pause.","is-live"); },
          onInterim:function(t){ if(t) mtSet("mt-2-res","Hearing: <strong>"+mtEsc(t)+"</strong>","is-live"); },
          onEnd:function(){},
          onResult:function(text, score){
            MT.busy=false; score=Math.round(score||0);
            var who={online:"the online recognizer","on-device":"Chrome's offline pack on this PC",offline:"the offline recognizer on this phone"}[ASR.lastEngine]||"the recognizer";
            if(!text){ mtSet("mt-2-res","⚠ <strong>The listener started but didn't catch any words.</strong> Run step 1 to check the level, then try again a little louder.","is-warn"); mlog("mic test: listener heard nothing","problem"); return; }
            if(score>=60){ mtSet("mt-2-res","✓ <strong>Listening works.</strong> Heard “"+mtEsc(text)+"” ("+score+"%), using "+who+".","is-good"); mlog("mic test: listening works ("+score+"%, "+(ASR.lastEngine||"?")+")","heard"); }
            else { mtSet("mt-2-res","⚠ <strong>The microphone and listener work</strong>, but it heard “"+mtEsc(text)+"” ("+score+"%), using "+who+". Tap Hear it first, then say it again slowly.","is-warn"); mlog("mic test: listening works, low match ("+score+"%)","normal"); }
          },
          onError:function(code){
            MT.busy=false;
            var msg=(code==="not-allowed")?"✗ <strong>The microphone is blocked for this app.</strong> "+mtBlockedHelp():"✗ "+mtEsc(errorMessage(code));
            mtSet("mt-2-res",msg,"is-bad"); mlog("mic test: listening failed ("+code+")","problem");
          } }); };
        try{ var b=hfBeep(880); if(b&&b.then) b.then(go,go); else go(); }catch(e){ go(); }
      }
      (function(){
        var open=document.getElementById("mt-btn"), panel=document.getElementById("mic-test");
        if(open&&panel) open.addEventListener("click",function(){ panel.hidden=!panel.hidden; if(!panel.hidden){ mtSet("mt-1-res","",""); mtSet("mt-2-res","",""); try{ panel.scrollIntoView({block:"nearest",behavior:"smooth"}); }catch(e){} } else mtRelease(); });
        var c=document.getElementById("mt-close"); if(c&&panel) c.addEventListener("click",function(){ mtRelease(); MT.busy=false; if(activeStop&&listening) activeStop(); panel.hidden=true; });
        var g1=document.getElementById("mt-1-go"); if(g1) g1.addEventListener("click",mtStep1);
        var g2=document.getElementById("mt-2-go"); if(g2) g2.addEventListener("click",mtStep2);
        var h=document.getElementById("mt-2-hear"); if(h) h.addEventListener("click",function(){ if("speechSynthesis" in window){ try{ sayNow([makeUtterance(MT.phrase,LP_LANG,0.8)]); }catch(e){} } });
      })();
'''

for app, cfg in APPS.items():
    p = f'{app}/index.html'
    s = open(p, encoding='utf8').read()
    def rep(a, b):
        global s
        assert s.count(a) == 1, (app, s.count(a), a[:90])
        s = s.replace(a, b)
    lc = 'th' if app.startswith('thai') else 'es'
    roman = (' (%s)' % cfg['ROMAN']) if cfg['ROMAN'] else ''
    rep('      /* recognizer card (device versions) */', CSS.strip('\n') + '\n      /* recognizer card (device versions) */')
    rep('              <button class="btn btn-ghost btn-small" type="button" id="tts-test">▶ &nbsp;Test voice</button>\n',
        '              <button class="btn btn-ghost btn-small" type="button" id="tts-test">▶ &nbsp;Test voice</button>\n' + BUTTON)
    rep('            <!-- SPEECH RECOGNIZER — which listener this device version uses (filled in by script) -->',
        PANEL.strip('\n').replace('@@PHRASE@@', cfg['PHRASE']).replace('@@ROMANHTML@@', roman).replace('@@LC@@', lc) + '\n\n            <!-- SPEECH RECOGNIZER — which listener this device version uses (filled in by script) -->')
    i = s.index('if($("tts-test")) $("tts-test").addEventListener("click",function(){')
    j = s.index('      });\n', i) + len('      });\n')
    s = s[:j] + JS.replace('@@PHRASE@@', cfg['PHRASE']) + s[j:]
    open(p, 'w', encoding='utf8').write(s)
    print(app, 'patched')
