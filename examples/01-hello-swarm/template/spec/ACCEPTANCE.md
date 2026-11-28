# Hello Swarm: acceptance

Done when `make verify` passes and each of these holds (`python -m hello` works as well as the `hello` script):

| # | Command | Output | Exit |
|---|---|---|---|
| A-1 | `hello` | `Hello, World!` | 0 |
| A-2 | `hello Ada` | `Hello, Ada!` | 0 |
| A-3 | `hello --lang ja` | `こんにちは、世界!` | 0 |
| A-4 | `hello --lang es Ada` | `¡Hola, Ada!` | 0 |
| A-5 | `hello --lang fr Ada` | `Bonjour, Ada !` | 0 |
| A-6 | `hello --lang xx` | stderr names `xx` and the known codes | 2 |
| A-7 | `hello --list` | `en`, `es`, `fr`, `ja` on four lines | 0 |
| A-8 | `hello --shout --lang es Ada` | `¡HOLA, ADA!` | 0 |
