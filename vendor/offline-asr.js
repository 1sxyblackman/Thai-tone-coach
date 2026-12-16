/* Offline speech recognizer for the practice apps (no internet needed once downloaded).
   Model: Thai Zipformer transducer (k2-fsa / icefall, trained on GigaSpeech2, Apache-2.0),
   int8 ONNX files from https://huggingface.co/yfyeung/icefall-asr-gigaspeech2-th-zipformer-2024-06-20
   Runs with onnxruntime-web (WebAssembly). Features match kaldi-native-fbank as used by sherpa-onnx:
   80 mel bins, 25 ms window, 10 ms shift, povey window, pre-emphasis 0.97, DC removal, no dither,
   snip_edges false, low 20 Hz, high nyquist-400 Hz. Decoding: greedy search (blank 0, unk 2). */
(function (global) {
  "use strict";
  var COMMIT = "e33c75c3e75fd0830acec75bc41f4e5d711bbec9";
  var BASE = "https://huggingface.co/yfyeung/icefall-asr-gigaspeech2-th-zipformer-2024-06-20/resolve/" + COMMIT + "/";
  var MIRROR = "https://huggingface.co/hello2937/mynamealert-thai-zipformer/resolve/main/";
  var FILES = [
    { key: "encoder", path: "exp/encoder-epoch-12-avg-5.int8.onnx", mirror: "encoder.int8.onnx", size: 154671320 },
    { key: "decoder", path: "exp/decoder-epoch-12-avg-5.int8.onnx", mirror: "decoder.int8.onnx", size: 1308690 },
    { key: "joiner", path: "exp/joiner-epoch-12-avg-5.int8.onnx", mirror: "joiner.int8.onnx", size: 1033417 },
    { key: "tokens", path: "data/lang_bpe_2000/tokens.txt", mirror: "tokens.txt", size: 39142 }
  ];
  var CACHE = "offline-thai-asr-v1";
  var ORT_DIR = (function () {
    try { var s = document.currentScript && document.currentScript.src; if (s) return s.replace(/[^\/]*$/, "") + "ort-1.31.1/"; } catch (e) {}
    return "/Thai-tone-coach/vendor/ort-1.31.1/";
  })();
  var TOTAL = FILES.reduce(function (a, f) { return a + f.size; }, 0);

  /* ---------- features (kaldi-compatible log-mel filterbank) ---------- */
  var SR = 16000, WIN = 400, SHIFT = 160, NFFT = 512, NMEL = 80;
  var povey = new Float32Array(WIN);
  for (var i = 0; i < WIN; i++) povey[i] = Math.pow(0.5 - 0.5 * Math.cos(2 * Math.PI * i / (WIN - 1)), 0.85);
  function mel(f) { return 1127 * Math.log(1 + f / 700); }
  var melBanks = (function () {
    var lowMel = mel(20), highMel = mel(SR / 2 - 400), delta = (highMel - lowMel) / (NMEL + 1), binW = SR / NFFT, banks = [];
    for (var b = 0; b < NMEL; b++) {
      var l = lowMel + b * delta, c = lowMel + (b + 1) * delta, r = lowMel + (b + 2) * delta, start = -1, w = [];
      for (var k = 0; k < NFFT / 2; k++) {
        var m = mel(binW * k);
        if (m > l && m < r) { if (start < 0) start = k; w.push(m <= c ? (m - l) / (c - l) : (r - m) / (r - c)); }
      }
      banks.push({ start: start, w: new Float32Array(w) });
    }
    return banks;
  })();
  // radix-2 FFT tables for NFFT=512
  var cosT = new Float32Array(NFFT / 2), sinT = new Float32Array(NFFT / 2), rev = new Uint16Array(NFFT);
  for (i = 0; i < NFFT / 2; i++) { cosT[i] = Math.cos(2 * Math.PI * i / NFFT); sinT[i] = -Math.sin(2 * Math.PI * i / NFFT); }
  for (i = 0, j = 0; i < NFFT; i++) { rev[i] = j; var bit = NFFT >> 1; while (j & bit) { j ^= bit; bit >>= 1; } j |= bit; }
  var j;
  function fft(re, im) {
    for (var a = 0; a < NFFT; a++) { var b = rev[a]; if (a < b) { var t = re[a]; re[a] = re[b]; re[b] = t; t = im[a]; im[a] = im[b]; im[b] = t; } }
    for (var size = 2; size <= NFFT; size <<= 1) {
      var half = size >> 1, step = NFFT / size;
      for (var s = 0; s < NFFT; s += size) {
        for (var k = 0, tw = 0; k < half; k++, tw += step) {
          var p = s + k, q = p + half, tr = re[q] * cosT[tw] - im[q] * sinT[tw], ti = re[q] * sinT[tw] + im[q] * cosT[tw];
          re[q] = re[p] - tr; im[q] = im[p] - ti; re[p] += tr; im[p] += ti;
        }
      }
    }
  }
  function fbank(x) {
    var n = x.length, T = Math.floor((n + SHIFT / 2) / SHIFT);
    var out = new Float32Array(T * NMEL), fr = new Float64Array(WIN), re = new Float64Array(NFFT), im = new Float64Array(NFFT), pw = new Float64Array(NFFT / 2 + 1);
    var EPS = 1.1920928955078125e-7;
    for (var t = 0; t < T; t++) {
      var start = t * SHIFT + SHIFT / 2 - WIN / 2, mean = 0;
      for (var i = 0; i < WIN; i++) {
        var s = start + i;
        while (s < 0 || s >= n) s = s < 0 ? -s - 1 : 2 * n - 1 - s;   // reflect at the edges (snip_edges=false)
        fr[i] = x[s]; mean += fr[i];
      }
      mean /= WIN;
      for (i = 0; i < WIN; i++) fr[i] -= mean;
      for (i = WIN - 1; i > 0; i--) fr[i] -= 0.97 * fr[i - 1];
      fr[0] -= 0.97 * fr[0];
      for (i = 0; i < NFFT; i++) { re[i] = i < WIN ? fr[i] * povey[i] : 0; im[i] = 0; }
      fft(re, im);
      for (i = 0; i <= NFFT / 2; i++) pw[i] = re[i] * re[i] + im[i] * im[i];
      for (var b = 0; b < NMEL; b++) {
        var bk = melBanks[b], e = 0;
        for (var k = 0; k < bk.w.length; k++) e += bk.w[k] * pw[bk.start + k];
        out[t * NMEL + b] = Math.log(Math.max(e, EPS));
      }
    }
    return { data: out, frames: T };
  }

  /* ---------- download / cache ---------- */
  function cacheOpen() { return global.caches ? caches.open(CACHE) : Promise.reject(new Error("no-cache-storage")); }
  function urlOf(f) { return BASE + f.path; }
  function isDownloaded() {
    return cacheOpen().then(function (c) {
      return Promise.all(FILES.map(function (f) { return c.match(urlOf(f)); })).then(function (r) { return r.every(Boolean); });
    }).catch(function () { return false; });
  }
  function fetchWithProgress(url, onBytes) {
    return fetch(url, { mode: "cors" }).then(function (res) {
      if (!res.ok) throw new Error("HTTP " + res.status);
      if (!res.body || !res.body.getReader) return res.arrayBuffer().then(function (b) { onBytes(b.byteLength); return b; });
      var reader = res.body.getReader(), chunks = [], got = 0;
      function pump() {
        return reader.read().then(function (r) {
          if (r.done) { var all = new Uint8Array(got), o = 0; chunks.forEach(function (c) { all.set(c, o); o += c.length; }); return all.buffer; }
          chunks.push(r.value); got += r.value.length; onBytes(r.value.length); return pump();
        });
      }
      return pump();
    });
  }
  var downloading = null;
  function download(onProgress) {
    if (downloading) return downloading;
    var done = 0;
    function tick(nb) { done += nb; if (onProgress) onProgress(Math.min(1, done / TOTAL), done, TOTAL); }
    downloading = cacheOpen().then(function (c) {
      var seq = Promise.resolve();
      FILES.forEach(function (f) {
        seq = seq.then(function () {
          return c.match(urlOf(f)).then(function (hit) {
            if (hit) { tick(f.size); return; }
            var before = done;
            return fetchWithProgress(urlOf(f), tick).catch(function () { done = before; return fetchWithProgress(MIRROR + f.mirror, tick); })
              .then(function (buf) {
                if (f.key !== "tokens" && buf.byteLength !== f.size) throw new Error("download incomplete: " + f.key);
                return c.put(urlOf(f), new Response(buf, { headers: { "Content-Type": "application/octet-stream" } }));
              });
          });
        });
      });
      // the recognizer engine itself (so it also works offline)
      seq = seq.then(function () { return Promise.all(["ort.wasm.min.js", "ort-wasm-simd-threaded.wasm", "ort-wasm-simd-threaded.mjs"].map(function (n) {
        return c.match(ORT_DIR + n).then(function (hit) { if (!hit) return fetch(ORT_DIR + n).then(function (r) { if (r.ok) return c.put(ORT_DIR + n, r); }); });
      })); });
      return seq;
    }).then(function () { downloading = null; return true; }, function (e) { downloading = null; throw e; });
    return downloading;
  }
  function remove() { sessions = null; loading = null; return global.caches ? caches.delete(CACHE) : Promise.resolve(); }

  /* ---------- engine ---------- */
  var sessions = null, loading = null, tokens = null;
  function loadOrt() {
    if (global.ort) return Promise.resolve(global.ort);
    return new Promise(function (resolve, reject) {
      var s = document.createElement("script"); s.src = ORT_DIR + "ort.wasm.min.js";
      s.onload = function () { global.ort ? resolve(global.ort) : reject(new Error("ort missing")); };
      s.onerror = function () { reject(new Error("ort load failed")); };
      document.head.appendChild(s);
    });
  }
  function load() {
    if (sessions) return Promise.resolve(sessions);
    if (loading) return loading;
    loading = Promise.all([loadOrt(), cacheOpen()]).then(function (r) {
      var ort = r[0], c = r[1];
      ort.env.wasm.wasmPaths = ORT_DIR;
      ort.env.wasm.numThreads = (global.crossOriginIsolated && navigator.hardwareConcurrency > 1) ? Math.min(4, navigator.hardwareConcurrency) : 1;
      function buf(key) { var f = FILES.filter(function (x) { return x.key === key; })[0]; return c.match(urlOf(f)).then(function (res) { if (!res) throw new Error("not-downloaded"); return res.arrayBuffer(); }); }
      return buf("tokens").then(function (tb) {
        tokens = [];
        new TextDecoder().decode(tb).split("\n").forEach(function (line) { var m = line.match(/^(.*) (\d+)\s*$/); if (m) tokens[+m[2]] = m[1]; });
        var opt = { executionProviders: ["wasm"], graphOptimizationLevel: "all" };
        return buf("encoder").then(function (b) { return ort.InferenceSession.create(new Uint8Array(b), opt); }).then(function (enc) {
          return Promise.all([buf("decoder"), buf("joiner")]).then(function (bs) {
            return Promise.all([ort.InferenceSession.create(new Uint8Array(bs[0]), opt), ort.InferenceSession.create(new Uint8Array(bs[1]), opt)]);
          }).then(function (dj) { sessions = { ort: ort, enc: enc, dec: dj[0], join: dj[1] }; return sessions; });
        });
      });
    }).catch(function (e) { loading = null; throw e; });
    return loading;
  }
  function normalizeThai(s) {
    s = s.replace(/[\u0e50-\u0e59]/g, function (d) { return String(d.charCodeAt(0) - 0x0e50); });   // Thai digits -> 0-9
    return s.replace(/ํา/g, "ำ").replace(/\s+/g, " ").trim();
  }
  function recognize(samples16k) {
    return load().then(function (S) {
      var ort = S.ort, f = fbank(samples16k);
      if (f.frames < 10) return "";
      var feeds = { x: new ort.Tensor("float32", f.data, [1, f.frames, NMEL]), x_lens: new ort.Tensor("int64", BigInt64Array.from([BigInt(f.frames)]), [1]) };
      return S.enc.run(feeds).then(function (eo) {
        var enc = eo.encoder_out, T = Number(eo.encoder_out_lens.data[0]), C = enc.dims[2], ed = enc.data;
        var hyp = [], ctx = [0, 0];
        function decOut() { return S.dec.run({ y: new ort.Tensor("int64", BigInt64Array.from(ctx.map(BigInt)), [1, 2]) }).then(function (o) { return o.decoder_out; }); }
        return decOut().then(function (dOut) {
          var t = 0;
          function step() {
            if (t >= T) return Promise.resolve();
            var frame = new ort.Tensor("float32", ed.subarray(t * C, (t + 1) * C), [1, C]);
            return S.join.run({ encoder_out: frame, decoder_out: dOut }).then(function (jo) {
              var lg = jo.logit.data, best = 0, bv = -Infinity;
              for (var k = 0; k < lg.length; k++) if (lg[k] > bv) { bv = lg[k]; best = k; }
              t++;
              if (best !== 0 && best !== 2) { hyp.push(best); ctx = [ctx[1], best]; return decOut().then(function (d) { dOut = d; return step(); }); }
              return step();
            });
          }
          return step();
        }).then(function () {
          return normalizeThai(hyp.map(function (id) { return tokens[id] || ""; }).join("").replace(/▁/g, " "));
        });
      });
    });
  }

  global.OfflineASR = { lang: "th-TH", totalBytes: TOTAL, isDownloaded: isDownloaded, download: download, remove: remove, load: load, recognize: recognize, fbank: fbank, isLoaded: function () { return !!sessions; } };
})(typeof window !== "undefined" ? window : globalThis);
