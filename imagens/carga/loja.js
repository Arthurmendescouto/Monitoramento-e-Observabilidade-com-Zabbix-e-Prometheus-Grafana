import http from 'k6/http';

const loja = 'http://loja.cafeplanalto.lab';
const janela = __ENV.JANELA_CARGA || '2m';

export const options = {
    dns: { ttl: '0', policy: 'onlyIPv4' },
    noConnectionReuse: true,
    discardResponseBodies: true,
    maxRedirects: 0,
    scenarios: {
        catalogo: {
            executor: 'constant-arrival-rate',
            rate: 8,
            timeUnit: '1s',
            duration: janela,
            preAllocatedVUs: 40,
            exec: 'consultarCatalogo',
            gracefulStop: '5s',
        },
        pedidos: {
            executor: 'constant-arrival-rate',
            rate: 2,
            timeUnit: '1s',
            duration: janela,
            preAllocatedVUs: 10,
            exec: 'criarPedido',
            gracefulStop: '5s',
        },
    },
};

export function consultarCatalogo() {
    http.get(`${loja}/produtos`, { timeout: '4s' });
}

export function criarPedido() {
    const produtoId = Math.random() < 0.5 ? 1 : 2;
    http.post(`${loja}/pedidos`, JSON.stringify({ produto_id: produtoId, quantidade: 1 }), {
        headers: { 'Content-Type': 'application/json' },
        timeout: '4s',
    });
}
