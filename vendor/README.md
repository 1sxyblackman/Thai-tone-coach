# Shared files for the offline Thai recognizer (Thai Practice, Fold version)

- `offline-asr.js`: feature extraction (Kaldi-compatible filterbank) and greedy transducer decoding, written for these apps.
- `ort-1.31.1/`: ONNX Runtime Web 1.31.1 (WebAssembly build), MIT License, Copyright (c) Microsoft Corporation. https://github.com/microsoft/onnxruntime
- The model is not stored here. The app downloads it on request from Hugging Face:
  `yfyeung/icefall-asr-gigaspeech2-th-zipformer-2024-06-20` (k2-fsa / icefall, trained on GigaSpeech2), Apache License 2.0, int8 files, pinned to commit e33c75c3e75fd0830acec75bc41f4e5d711bbec9.
