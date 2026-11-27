BEGIN;

CREATE TABLE produtos (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nome text NOT NULL,
    preco_centavos integer NOT NULL CHECK (preco_centavos > 0)
);

CREATE TABLE pedidos (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    produto_id integer NOT NULL REFERENCES produtos(id),
    quantidade integer NOT NULL CHECK (quantidade BETWEEN 1 AND 100),
    preco_unitario_centavos integer NOT NULL CHECK (preco_unitario_centavos > 0),
    criado_em timestamptz NOT NULL DEFAULT now()
);

INSERT INTO produtos (nome, preco_centavos) VALUES
    ('Café Catuaí 250 g', 2590),
    ('Café Bourbon 250 g', 3290);

COMMIT;