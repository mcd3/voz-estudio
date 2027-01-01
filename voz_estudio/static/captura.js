class AudioDictado extends AudioWorkletProcessor {
  constructor(){super();this.buf=new Float32Array(2048);this.i=0;this.port.onmessage=()=>{this.port.postMessage(this.buf.slice(0,this.i));this.port.postMessage(null);this.done=true}}
  process(inputs){
    if(this.done)return false
    for(const x of inputs[0][0]||[]){
      this.buf[this.i++]=x
      if(this.i===this.buf.length){this.port.postMessage(this.buf);this.i=0}
    }
    return true
  }
}
registerProcessor('dictado',AudioDictado)
