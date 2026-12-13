import { useState, type FormEvent } from 'react';

import logo from '../assets/logo.png';
import { CLASSE_CARTAO } from '../components/Cartao';
import { Campo, Recado } from '../components/ui';
import { useCarregar } from '../hooks/useCarregar';
import { BOTAO, CAMPO } from '../lib/estilos';
import { guardarToken, NOME_PERFIL, type Agente } from '../lib/sessao';
import { API_URL, ErroApi } from '../services/api';
import { entrar, getSistema } from '../services/central';

export function Entrar({ onEntrar, encerrada }: { onEntrar: (agente: Agente) => void; encerrada: boolean }) {
  const sistema = useCarregar(getSistema, []);
  const [usuario, setUsuario] = useState('');
  const [senha, setSenha] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const acessar = async (nome: string, chave: string) => {
    setEnviando(true);
    setErro(null);
    try {
      const sessao = await entrar(nome, chave);
      guardarToken(sessao.token);
      onEntrar(sessao.agente);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
      setEnviando(false);
    }
  };
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    void acessar(usuario, senha);
  };

  return (
    <main className="min-h-screen bg-light-surface flex items-center justify-center p-gutter-lg">
      <div className={`${CLASSE_CARTAO} w-full max-w-md flex flex-col gap-gutter-lg`}>
        <img src={logo} alt="PluVigia Pelotas" className="w-56 h-auto self-center" />
        <h1 className="font-headline text-headline-md text-light-on-surface text-center">Central da Defesa Civil</h1>
        {encerrada && <Recado>Sua sessão terminou. Entre de novo para continuar.</Recado>}
        {sistema.erro && <Recado tom="erro">Sem contato com a API em {API_URL}. Confira se ela está rodando.</Recado>}
        <form onSubmit={enviar} className="flex flex-col gap-gutter-md">
          <Campo rotulo="Usuário">
            <input required autoComplete="username" value={usuario} onChange={(e) => setUsuario(e.target.value)} className={CAMPO} />
          </Campo>
          <Campo rotulo="Senha">
            <input required type="password" autoComplete="current-password" value={senha} onChange={(e) => setSenha(e.target.value)} className={CAMPO} />
          </Campo>
          {erro && <Recado tom="erro">{erro}</Recado>}
          <button type="submit" disabled={enviando} className={BOTAO.primario}>{enviando ? 'Entrando…' : 'Entrar'}</button>
        </form>
        {sistema.dados?.demo && (
          <section aria-label="Usuários de demonstração" className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md">
            <p className="font-body text-body-md text-light-on-surface-variant">
              Demonstração neste computador: nenhum aviso é enviado de verdade. Entre com um perfil de teste:
            </p>
            <div className="grid grid-cols-2 gap-gutter-sm">
              {sistema.dados.agentes_demo.map((a) => (
                <button key={a.usuario} type="button" disabled={enviando} onClick={() => void acessar(a.usuario, a.senha)} className={BOTAO.secundario}>
                  {NOME_PERFIL[a.perfil]}
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
