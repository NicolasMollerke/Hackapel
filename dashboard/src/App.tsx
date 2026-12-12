import { useEffect, useMemo, useState } from 'react';

import { FloodMap } from './components/FloodMap';
import { SAMPLE_PREDICTIONS } from './data/sample';
import {
  API_URL,
  getPredictions,
  reviewPrediction,
  type Decision,
  type Prediction,
  type PredictionStatus,
} from './services/api';
import './App.css';

const STATUS_LABEL: Record<PredictionStatus, string> = {
  pendente: 'Pendente',
  aprovada: 'Aprovada',
  ajustada: 'Ajustada',
  rejeitada: 'Rejeitada',
};

const DECISION_STATUS: Record<Decision, PredictionStatus> = {
  aprovar: 'aprovada',
  ajustar: 'ajustada',
  rejeitar: 'rejeitada',
};

function formatDate(iso: string) {
  return new Date(iso).toLocaleString('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export default function App() {
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [usingSample, setUsingSample] = useState(false);
  const [justification, setJustification] = useState('');
  const [adjustedLevel, setAdjustedLevel] = useState('');
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    getPredictions()
      .then((data) => {
        setPredictions(data);
        setSelectedId(data[0]?.id ?? null);
      })
      .catch(() => {
        setUsingSample(true);
        setPredictions(SAMPLE_PREDICTIONS);
        setSelectedId(SAMPLE_PREDICTIONS[0].id);
      });
  }, []);

  const selected = useMemo(
    () => predictions.find((p) => p.id === selectedId) ?? null,
    [predictions, selectedId],
  );

  function select(id: number) {
    setSelectedId(id);
    setJustification('');
    setAdjustedLevel('');
    setMessage(null);
  }

  async function decide(decision: Decision) {
    if (!selected) return;
    if (!justification.trim()) {
      setMessage('Escreva uma justificativa antes de decidir.');
      return;
    }
    const level = Number(adjustedLevel.replace(',', '.'));
    if (decision === 'ajustar' && !(level > 0)) {
      setMessage('Informe o nível ajustado, em metros.');
      return;
    }

    const review = {
      decision,
      justification: justification.trim(),
      ...(decision === 'ajustar' ? { adjusted_level_m: level } : {}),
    };

    try {
      const updated = usingSample
        ? {
            ...selected,
            status: DECISION_STATUS[decision],
            predicted_level_m: decision === 'ajustar' ? level : selected.predicted_level_m,
          }
        : await reviewPrediction(selected.id, review);

      setPredictions((list) => list.map((p) => (p.id === updated.id ? updated : p)));
      setMessage(
        decision === 'rejeitar'
          ? 'Previsão rejeitada. Nada foi enviado à população.'
          : 'Decisão registrada. O alerta será publicado no app.',
      );
      setJustification('');
      setAdjustedLevel('');
    } catch {
      setMessage('Não foi possível registrar a decisão. Verifique o backend.');
    }
  }

  return (
    <div className="layout">
      <header className="header">
        <div>
          <h1>Painel da Defesa Civil</h1>
          <p>Validação de previsões de enchente · Pelotas</p>
        </div>
        {usingSample ? (
          <span className="badge badge-warning">
            Dados de exemplo: sem a rota /predictions em {API_URL}
          </span>
        ) : (
          <span className="badge badge-ok">Conectado ao backend</span>
        )}
      </header>

      <aside className="sidebar">
        <h2>Previsões</h2>
        {predictions.length === 0 ? <p className="muted">Nenhuma previsão ainda.</p> : null}
        <ul>
          {predictions.map((p) => (
            <li key={p.id}>
              <button
                className={`prediction ${p.id === selectedId ? 'is-selected' : ''}`}
                onClick={() => select(p.id)}>
                <span className="prediction-level">{p.predicted_level_m.toFixed(1)} m</span>
                <span className="prediction-meta">
                  em {p.horizon_hours} h · {formatDate(p.created_at)}
                </span>
                <span className={`status status-${p.status}`}>{STATUS_LABEL[p.status]}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <main className="main">
        <FloodMap floodArea={selected?.flood_area} />
      </main>

      <section className="details">
        {selected ? (
          <>
            <h2>Previsão #{selected.id}</h2>
            <dl className="facts">
              <div>
                <dt>Nível previsto</dt>
                <dd>{selected.predicted_level_m.toFixed(2)} m</dd>
              </div>
              <div>
                <dt>Horizonte</dt>
                <dd>{selected.horizon_hours} h</dd>
              </div>
              <div>
                <dt>Chuva (24 h)</dt>
                <dd>{selected.inputs.rain_mm_24h ?? '–'} mm</dd>
              </div>
              <div>
                <dt>Nível da laguna</dt>
                <dd>{selected.inputs.laguna_level_m ?? '–'} m</dd>
              </div>
              <div>
                <dt>Vento</dt>
                <dd>{selected.inputs.wind ?? '–'}</dd>
              </div>
              <div>
                <dt>Residências atingidas</dt>
                <dd>{selected.affected_residences?.toLocaleString('pt-BR') ?? 'a calcular'}</dd>
              </div>
            </dl>

            {selected.status === 'pendente' ? (
              <div className="review">
                <label>
                  Justificativa
                  <textarea
                    value={justification}
                    onChange={(e) => setJustification(e.target.value)}
                    placeholder="Ex.: confere com a régua do Canal São Gonçalo às 9h."
                    rows={3}
                  />
                </label>
                <label>
                  Nível ajustado (m), só para "Ajustar"
                  <input
                    value={adjustedLevel}
                    onChange={(e) => setAdjustedLevel(e.target.value)}
                    inputMode="decimal"
                    placeholder="2,4"
                  />
                </label>
                <div className="actions">
                  <button className="btn btn-approve" onClick={() => decide('aprovar')}>
                    Aprovar e publicar
                  </button>
                  <button className="btn btn-adjust" onClick={() => decide('ajustar')}>
                    Ajustar nível
                  </button>
                  <button className="btn btn-reject" onClick={() => decide('rejeitar')}>
                    Rejeitar
                  </button>
                </div>
              </div>
            ) : (
              <p className="muted">
                Esta previsão já foi {STATUS_LABEL[selected.status].toLowerCase()}.
              </p>
            )}
            {message ? <p className="message">{message}</p> : null}
          </>
        ) : (
          <p className="muted">Selecione uma previsão.</p>
        )}
      </section>
    </div>
  );
}
