# Universo Mitológico v3

Simulador modular de civilizações míticas, personagens históricos e julgamento divino.

![Universo Mitológico em funcionamento](assets/universo-inicial.png.webp)

## Instalação

```bash
pip install -r requirements.txt
python main.py --seed 42
```

Simulação sem janela:

```bash
python headless.py --years 300 --seed 1 --report 50 --png mapa.png
```

## Estrutura

- `config.py`: constantes do mundo, tempo e economia.
- `species.py`: atributos e afinidades das espécies.
- `world.py`: geração e evolução do terreno.
- `universe.py`: economia, expansão, diplomacia, guerras, eventos, personagens e integração do Tribunal.
- `mythology.py`: personagens históricos, os 25 deuses e as cinco provas divinas.
- `viewmodel.py`: renderização do mapa em imagem.
- `main.py`: interface Pygame.
- `headless.py`: simulação e relatórios sem janela.

## Novas mecânicas

### Equilíbrio das espécies
Vampiros e dragões receberam ajustes graduais de reprodução e sobrevivência. Dragões sofrem menos baixas em combate. O surgimento de novos povos favorece espécies raras, sem impedir que sejam derrotadas ou extintas.

### Fronteiras
A expansão considera coesão territorial e continuidade, reduzindo pontas isoladas e padrões excessivamente quadriculados.

### Personagens
Cada civilização possui um líder com idade, ambição, sabedoria, coragem, carisma, integridade e feitos. Guerras, períodos de paz e investimento em conhecimento podem marcar sua trajetória. Líderes envelhecem, morrem e são sucedidos. A personalidade influencia gradualmente a diplomacia e a agressividade do povo.

### Tribunal dos 25 deuses
A ascensão deixou de ser automática. Uma pessoa excepcional ou uma civilização avançada pode ser convocada. Os 25 deuses avaliam o candidato segundo seus próprios princípios. O julgamento tem cinco provas:

1. Sobrevivência
2. Vontade
3. Sabedoria
4. Sacrifício
5. Equilíbrio

O candidato pode avançar, falhar e receber novas chances, ser rejeitado ou morrer. Se pelo menos 13 deuses vetarem a abertura do julgamento, o Tribunal pode decretar uma Era Fechada, bloqueando novas ascensões por 50 anos. A aprovação final cria uma entidade divina associada ao candidato ou à civilização.

## Tempo

O motor avança cinco dias por passo. São 73 passos por ano simulado. A velocidade nominal da interface permanece configurada para 15 segundos por ano.

## Observações de compatibilidade

O motor headless usa NumPy. A interface gráfica requer Pygame. A interface foi atualizada no código, mas deve ser testada em uma máquina com Pygame instalado.
