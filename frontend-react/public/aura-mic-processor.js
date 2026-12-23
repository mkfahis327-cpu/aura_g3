class AuraMicProcessor extends AudioWorkletProcessor {
  process(inputs, outputs) {
    const input = inputs[0];
    const output = outputs[0];

    if (input && input[0]) {
      const samples = new Float32Array(input[0]);
      this.port.postMessage(samples, [samples.buffer]);
    }

    if (output) {
      for (const channel of output) channel.fill(0);
    }

    return true;
  }
}

registerProcessor("aura-mic-processor", AuraMicProcessor);
