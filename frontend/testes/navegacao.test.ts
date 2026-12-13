// Regressões da navegação do PR #15, pelo código-fonte: não substitui abrir o app num aparelho.
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';

const ler = (arquivo: string) => readFileSync(new URL(`../src/${arquivo}`, import.meta.url), 'utf8');
const ABAS = [['index', 'Mapa'], ['alertas', 'Alertas'], ['socorro', 'Socorro'], ['relatos', 'Relatos']];
const TELAS = ABAS.map(([rota]) => ({ rota, codigo: ler(`app/${rota}.tsx`) }));

test('as quatro abas existem, na mesma ordem, no aparelho e na web', () => {
  const nativas = [...ler('components/app-tabs.tsx').matchAll(/Trigger name="(\w+)">\s*<NativeTabs\.Trigger\.Label>(.+?)</g)];
  const web = [...ler('components/app-tabs.web.tsx').matchAll(/TabTrigger name="(\w+)"[^>]*>\s*<TabButton[^>]*>(.+?)</g)];
  for (const lista of [nativas, web]) assert.deepEqual(lista.map((m) => [m[1], m[2]]), ABAS);
  assert.deepEqual(readdirSync(new URL('../src/app', import.meta.url)).sort(), ['_layout.tsx', ...ABAS.map(([r]) => `${r}.tsx`)].sort());
});

test('cada aba tem ícone no iOS, no Android e na web', () => {
  const icones = [...ler('components/app-tabs.tsx').matchAll(/Trigger\.Icon sf="([^"]+)" md="([^"]+)"/g)];
  assert.equal(icones.length, 4);
  assert.equal(new Set(icones.map((m) => m[1])).size, 4);
  assert.equal([...ler('components/app-tabs.web.tsx').matchAll(/<TabButton icon="[^"]+"/g)].length, 4);
});

test('cada tela tem um cabeçalho só, abaixo da área segura', () => {
  for (const { rota, codigo } of TELAS) {
    const cabecalhos = (codigo.match(/<(Screen|StatusHeader)\b/g) ?? []).length;
    assert.equal(cabecalhos, 1, rota);
    assert.doesNotMatch(codigo, /<Stack|headerShown|<StatusBar/, rota);
  }
  for (const c of ['screen', 'status-header']) assert.match(ler(`components/${c}.tsx`), /paddingTop: top \+ \d+/);
  assert.equal((ler('app/_layout.tsx').match(/<StatusBar style="dark"/g) ?? []).length, 1);
});

test('todo botão diz o que é para o leitor de tela', () => {
  const arquivos = ['app/socorro.tsx', 'app/relatos.tsx', 'components/mapa/shelter-sheet.tsx', 'components/mapa/locate-button.tsx', 'components/mapa/layers-menu.tsx', 'components/pedidos/aviso-demonstracao.tsx', 'components/pedidos/lista-pedidos.tsx'];
  for (const a of arquivos) {
    const codigo = ler(a);
    const botoes = codigo.match(/<Pressable\b/g)?.length ?? 0;
    assert.ok(botoes > 0, a);
    assert.ok((codigo.match(/accessibilityRole="(button|radio|checkbox|switch|menuitem)"/g)?.length ?? 0) >= botoes, a);
  }
});

test('o aviso de demonstração vem antes do botão de socorro e de relato', () => {
  for (const { rota, codigo } of TELAS.filter((t) => ['socorro', 'relatos'].includes(t.rota))) {
    const aviso = codigo.indexOf('<AvisoDemonstracao');
    assert.ok(aviso > 0 && aviso < codigo.indexOf('<Pressable', codigo.indexOf('<Screen')), rota);
    assert.doesNotMatch(codigo, /enviado (à|para a) Defesa Civil|autoridades foram/i, rota);
  }
});

test('os imports de @/ apontam para arquivos que existem', () => {
  for (const arquivo of readdirSync(new URL('../src', import.meta.url), { recursive: true }) as string[]) {
    if (!/\.tsx?$/.test(arquivo)) continue;
    for (const [, alvo] of ler(arquivo).matchAll(/(?:from|import) '@\/([^']+)'/g)) {
      const achou = ['', '.ts', '.tsx', '.js', '.web.tsx', '/index.ts'].some((fim) => existsSync(new URL(`../src/${alvo}${fim}`, import.meta.url)));
      assert.ok(achou, `${arquivo}: @/${alvo}`);
    }
  }
});
