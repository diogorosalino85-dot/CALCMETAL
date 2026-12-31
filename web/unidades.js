// CalcMetal - sistema de unidades da INTERFACE.
// Internamente (calculo, arquivos .json, servidor) tudo continua em kN e m. Esta camada so converte
// o que e mostrado e o que e digitado: forca kN | kgf, comprimento m | cm, e as derivadas.

const G = 9.80665;                                    // 1 kgf = 9,80665 N
const FF = {kN: 1, kgf: 1000 / G};                    // kN -> unidade de forca
const FL = {m: 1, cm: 100};                           // m  -> unidade de comprimento

function lerPreferencias() {
  try {
    if (typeof localStorage === 'undefined') return {};
    return JSON.parse(localStorage.getItem('calcmetal.unidades') || '{}');
  } catch {
    return {};
  }
}

export const UN = (() => {
  let forca = 'kN', comp = 'm';
  const s = lerPreferencias();
  if (FF[s.forca]) forca = s.forca;
  if (FL[s.comp]) comp = s.comp;
  const f = () => FF[forca], l = () => FL[comp];
  const ouvintes = [];
  return {
    get forca() { return forca; }, get comp() { return comp; },
    definir(nf, nc) {
      if (FF[nf]) forca = nf; if (FL[nc]) comp = nc;
      try { if (typeof localStorage !== 'undefined') localStorage.setItem('calcmetal.unidades', JSON.stringify({forca, comp})); } catch { /* ignora */ }
      ouvintes.forEach(fn => fn());
    },
    aoMudar(fn) { ouvintes.push(fn); },
    // interno (kN, m) -> exibido
    F: v => v * f(), L: v => v * l(), Q: v => v * f() / l(), M: v => v * f() * l(), P: v => v * f() / (l() * l()),
    // exibido -> interno (kN, m)
    iF: v => v / f(), iL: v => v / l(), iQ: v => v * l() / f(), iM: v => v / (f() * l()), iP: v => v * l() * l() / f(),
    // rotulos
    get f() { return forca; }, get l() { return comp; },
    get q() { return `${forca}/${comp}`; }, get m() { return `${forca}·${comp}`; }, get p() { return `${forca}/${comp}²`; },
    // casas decimais sugeridas: kgf e cm geram numeros maiores
    dF(d) { return forca === 'kgf' ? Math.max(0, d - 2) : d; },
    dL(d) { return comp === 'cm' ? Math.max(0, d - 2) : d; },
    // esforco por componente: momentos/torcao -> M, demais -> F
    E(c, v) { return (c.startsWith('M') || c === 'T') ? v * f() * l() : v * f(); },
    rE(c) { return (c.startsWith('M') || c === 'T') ? `${forca}·${comp}` : forca; },
  };
})();

// formato com casas decimais pelo tamanho do numero (kN/cm2 gera 0,0000449; kgf/m2 gera 45,8)
export function fmtS(v) {
  if (v === null || v === undefined || !isFinite(v)) return '—';
  const a = Math.abs(v);
  if (a === 0) return '0';
  if (a >= 1000) return v.toFixed(0);
  if (a >= 100) return v.toFixed(1);
  if (a >= 1) return v.toFixed(2);
  if (a >= 0.01) return v.toFixed(3);
  return v.toPrecision(3);
}
export const fmtP = v => fmtS(UN.P(v));        // pressao (interno kN/m2)

// texto vindo do motor com valores em kN ou kN.m -> unidade da interface ("ate 1.04 kN.m" -> "ate 106,05 kgf·m")
export function unTxt(t) {
  return String(t).replace(/(\d+(?:[.,]\d+)?) kN(?:([.·])m)?(?![\w/²])/g, (_, n, mom) => {
    const v = +n.replace(',', '.'), x = mom ? UN.M(v) : UN.F(v);
    return `${x.toFixed(Math.abs(x) >= 100 ? 0 : 2).replace('.', ',')} ${mom ? UN.m : UN.f}`;
  });
}

// valor convertido para um campo editavel (sem ruido de ponto flutuante: 0.30000000000000004 -> 0.3)
export function vUN(v) { return (v === undefined || v === null || v === '') ? '' : String(+Number(v).toPrecision(10)); }
