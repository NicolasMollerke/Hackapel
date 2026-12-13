/** Toca três bipes neste computador, para conferir o aviso sonoro. Não envia nada a ninguém. */
export async function tocarSomDeTeste() {
  const audio = new AudioContext();
  const volume = audio.createGain();
  volume.connect(audio.destination);
  volume.gain.value = 0.15;
  const fins = [0, 0.45, 0.9].map((inicio) => {
    const bipe = audio.createOscillator();
    bipe.frequency.value = 880;
    bipe.connect(volume);
    bipe.start(audio.currentTime + inicio);
    bipe.stop(audio.currentTime + inicio + 0.3);
    return new Promise((fim) => (bipe.onended = fim));
  });
  await Promise.all(fins);
  await audio.close();
}
