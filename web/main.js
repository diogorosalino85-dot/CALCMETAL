// CalcMetal - ponto de entrada ES Module: inicializa os modulos na ordem correta.
import { estado } from './estado.js';
import { UN } from './unidades.js';
import { CAD, initCad } from './cad.js';
import { VINC, initVinculos } from './vinculos.js';
import { initTravamentos } from './travamentos.js';
import { initEixos } from './eixos.js';
import { initCargasBarra } from './cargas_barra.js';
import { initCopiarPropriedades } from './copiar_propriedades.js';
import { initSeletorPerfil } from './seletor_perfil.js';
import { initLajeMista } from './laje_mista.js';
import { initArquivos } from './arquivos.js';
import { initRelatorio } from './relatorio.js';
import { initCalc } from './calculadora.js';
import { initFerramentas } from './ferramentas.js';
import { initPranchas } from './pranchas.js';
import { initRevitUI } from './revit_ui.js';
import { initEngenhariaAvancada } from './engenharia_avancada.js';
import { initCargasUI } from './cargas_ui.js';
import { iniciar, carregarModelo, calcular } from './app.js';

// Mantem referencias no escopo global para inspecao e autotestes (#autoteste)
window.CAD = CAD;
window.VINC = VINC;
window.UN = UN;
window.CalcMetal = { estado, CAD, VINC, UN, carregarModelo, calcular };

initCad();
initVinculos();
initTravamentos();
initEixos();
initCargasBarra();
initCopiarPropriedades();
initSeletorPerfil();
initLajeMista();
initArquivos();
initRelatorio();
initFerramentas();
initPranchas();
initEngenhariaAvancada();
initCargasUI();
initRevitUI();
await iniciar();
initCalc();
