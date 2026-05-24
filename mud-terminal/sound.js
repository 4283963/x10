/**
 * Web Audio API 环境音效合成器。
 * 用纯合成方式生成各种循环背景音，无需外部音频文件。
 */
class SoundManager {
  constructor() {
    this.ctx = null;
    this.currentSound = null;
    this.currentNodes = [];
    this.masterGain = null;
    this.muted = false;
    this._unlocked = false;
  }

  _ensureContext() {
    if (this.ctx) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    this.ctx = new AC();
    this.masterGain = this.ctx.createGain();
    this.masterGain.gain.value = 0.35;
    this.masterGain.connect(this.ctx.destination);
  }

  async unlock() {
    this._ensureContext();
    if (!this.ctx || this._unlocked) return;
    if (this.ctx.state === "suspended") {
      try {
        await this.ctx.resume();
      } catch (e) { /* ignore */ }
    }
    this._unlocked = true;
  }

  _createNoiseBuffer(duration = 2) {
    const len = this.ctx.sampleRate * duration;
    const buf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < len; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    return buf;
  }

  _createPinkNoiseBuffer(duration = 2) {
    const len = this.ctx.sampleRate * duration;
    const buf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const data = buf.getChannelData(0);
    let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
    for (let i = 0; i < len; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.99886 * b0 + white * 0.0555179;
      b1 = 0.99332 * b1 + white * 0.0750759;
      b2 = 0.96900 * b2 + white * 0.1538520;
      b3 = 0.86650 * b3 + white * 0.3104856;
      b4 = 0.55000 * b4 + white * 0.5329522;
      b5 = -0.7616 * b5 - white * 0.0168980;
      data[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.11;
      b6 = white * 0.115926;
    }
    return buf;
  }

  _stopCurrent() {
    for (const n of this.currentNodes) {
      try {
        if (n.stop) n.stop();
      } catch (e) { /* ignore */ }
      try { n.disconnect(); } catch (e) { /* ignore */ }
    }
    this.currentNodes = [];
  }

  _makeLoopSource(buffer) {
    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;
    return src;
  }

  /**
   * 播放指定声音标签。支持：
   *   town, forest, cave, river, rain, thunder, wind, silence
   */
  play(tag) {
    this._ensureContext();
    if (!this.ctx) return;
    if (tag === this.currentSound) return;
    this._stopCurrent();
    this.currentSound = tag;

    switch (tag) {
      case "rain":    this._playRain(); break;
      case "thunder": this._playThunder(); break;
      case "wind":    this._playWind(); break;
      case "forest":  this._playForest(); break;
      case "cave":    this._playCave(); break;
      case "river":   this._playRiver(); break;
      case "town":    this._playTown(); break;
      case "silence":
      case null:
      case undefined:
      default:
        this.currentSound = null;
        break;
    }
  }

  _connectChain(...nodes) {
    for (let i = 0; i < nodes.length - 1; i++) {
      nodes[i].connect(nodes[i + 1]);
    }
    nodes[nodes.length - 1].connect(this.masterGain);
    this.currentNodes.push(...nodes);
  }

  _playRain() {
    const buf = this._createNoiseBuffer(3);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 1200;
    filter.Q.value = 0.5;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.5;
    this._connectChain(src, filter, gain);
    src.start();
  }

  _playThunder() {
    const buf = this._createPinkNoiseBuffer(4);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 200;
    filter.Q.value = 1;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.7;
    this._connectChain(src, filter, gain);
    src.start();

    // 定时的雷声爆发
    const boom = () => {
      if (this.currentSound !== "thunder") return;
      const now = this.ctx.currentTime;
      const burst = this.ctx.createBufferSource();
      burst.buffer = this._createPinkNoiseBuffer(1.2);
      const bFilter = this.ctx.createBiquadFilter();
      bFilter.type = "lowpass";
      bFilter.frequency.value = 120;
      bFilter.Q.value = 2;
      const bGain = this.ctx.createGain();
      bGain.gain.setValueAtTime(0, now);
      bGain.gain.linearRampToValueAtTime(1.2, now + 0.05);
      bGain.gain.exponentialRampToValueAtTime(0.001, now + 1.0);
      burst.connect(bFilter).connect(bGain).connect(this.masterGain);
      this.currentNodes.push(burst, bFilter, bGain);
      burst.start(now);
      burst.stop(now + 1.2);
      setTimeout(boom, 8000 + Math.random() * 12000);
    };
    setTimeout(boom, 3000);
  }

  _playWind() {
    const buf = this._createNoiseBuffer(4);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = 400;
    filter.Q.value = 0.8;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.4;

    // 风的强度缓慢变化
    const lfo = this.ctx.createOscillator();
    lfo.frequency.value = 0.15;
    const lfoGain = this.ctx.createGain();
    lfoGain.gain.value = 0.25;
    lfo.connect(lfoGain).connect(gain.gain);
    lfo.start();

    this._connectChain(src, filter, gain);
    src.start();
  }

  _playForest() {
    const buf = this._createPinkNoiseBuffer(3);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = 600;
    filter.Q.value = 1.2;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.25;
    this._connectChain(src, filter, gain);
    src.start();

    // 偶尔的鸟叫
    const bird = () => {
      if (this.currentSound !== "forest") return;
      const now = this.ctx.currentTime;
      const osc = this.ctx.createOscillator();
      osc.type = "sine";
      const baseFreq = 1200 + Math.random() * 800;
      osc.frequency.setValueAtTime(baseFreq, now);
      osc.frequency.linearRampToValueAtTime(baseFreq * 1.3, now + 0.08);
      osc.frequency.linearRampToValueAtTime(baseFreq * 0.9, now + 0.16);
      const bGain = this.ctx.createGain();
      bGain.gain.setValueAtTime(0, now);
      bGain.gain.linearRampToValueAtTime(0.15, now + 0.02);
      bGain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
      osc.connect(bGain).connect(this.masterGain);
      this.currentNodes.push(osc, bGain);
      osc.start(now);
      osc.stop(now + 0.3);
      setTimeout(bird, 4000 + Math.random() * 8000);
    };
    setTimeout(bird, 2000);
  }

  _playCave() {
    const buf = this._createPinkNoiseBuffer(4);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 180;
    filter.Q.value = 2;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.35;

    // 低频 drone
    const osc = this.ctx.createOscillator();
    osc.type = "sine";
    osc.frequency.value = 55;
    const oscGain = this.ctx.createGain();
    oscGain.gain.value = 0.12;
    osc.connect(oscGain).connect(this.masterGain);
    osc.start();

    this._connectChain(src, filter, gain);
    src.start();
  }

  _playRiver() {
    const buf = this._createNoiseBuffer(4);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = 800;
    filter.Q.value = 0.7;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.3;

    // 水流缓慢变化
    const lfo = this.ctx.createOscillator();
    lfo.frequency.value = 0.2;
    const lfoGain = this.ctx.createGain();
    lfoGain.gain.value = 200;
    lfo.connect(lfoGain).connect(filter.frequency);
    lfo.start();

    this._connectChain(src, filter, gain);
    src.start();
  }

  _playTown() {
    const buf = this._createPinkNoiseBuffer(3);
    const src = this._makeLoopSource(buf);
    const filter = this.ctx.createBiquadFilter();
    filter.type = "bandpass";
    filter.frequency.value = 350;
    filter.Q.value = 1.5;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.18;
    this._connectChain(src, filter, gain);
    src.start();

    // 偶尔的人声/脚步
    const murmur = () => {
      if (this.currentSound !== "town") return;
      const now = this.ctx.currentTime;
      const osc = this.ctx.createOscillator();
      osc.type = "triangle";
      osc.frequency.value = 180 + Math.random() * 60;
      const mGain = this.ctx.createGain();
      mGain.gain.setValueAtTime(0, now);
      mGain.gain.linearRampToValueAtTime(0.06, now + 0.1);
      mGain.gain.exponentialRampToValueAtTime(0.001, now + 0.5);
      const mFilter = this.ctx.createBiquadFilter();
      mFilter.type = "lowpass";
      mFilter.frequency.value = 500;
      osc.connect(mFilter).connect(mGain).connect(this.masterGain);
      this.currentNodes.push(osc, mFilter, mGain);
      osc.start(now);
      osc.stop(now + 0.6);
      setTimeout(murmur, 3000 + Math.random() * 6000);
    };
    setTimeout(murmur, 1500);
  }

  toggleMute() {
    this._ensureContext();
    if (!this.masterGain) return;
    this.muted = !this.muted;
    this.masterGain.gain.value = this.muted ? 0 : 0.35;
    return this.muted;
  }
}

window.SoundManager = SoundManager;
