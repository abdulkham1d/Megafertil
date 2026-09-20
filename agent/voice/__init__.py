"""Phase 2a voice plumbing on CPU (CLAUDE.md section 3, Russian only).

    transport.input -> Silero VAD -> faster-whisper STT (language ID per utterance)
    -> user-turn controller -> DialogueProcessor (the Phase 1 controller, unchanged)
    -> Piper TTS (sentence by sentence) -> recorder -> transport.output

Two transports: the local microphone / speakers (PyAudio) and a WAV-file transport that
plays scripted caller audio for tests. Latency targets are Phase 2b (GPU); here every
stage is instrumented and stored per Turn so the "before GPU" baseline is measurable.
"""
