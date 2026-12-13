import { useEffect, useState } from 'react';

/** Hora do computador, atualizada a cada `intervaloMs` (o render continua puro). */
export function useAgora(intervaloMs = 30_000): Date {
  const [agora, setAgora] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setAgora(new Date()), intervaloMs);
    return () => clearInterval(timer);
  }, [intervaloMs]);
  return agora;
}
