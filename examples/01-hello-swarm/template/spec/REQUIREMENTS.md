# Hello Swarm: requirements

A command-line greeter, `hello`, written in Python 3.10+ with only the standard library.

- **R-1** `hello` prints `Hello, World!` and exits 0.
- **R-2** `hello NAME` prints `Hello, NAME!`.
- **R-3** `hello --lang LANG [NAME]` greets in another language: `en` (`Hello, NAME!`), `ja` (`こんにちは、NAME!`), `es` (`¡Hola, NAME!`), `fr` (`Bonjour, NAME !`). Without NAME, NAME is `World` in `en`, `世界` in `ja`, `Mundo` in `es`, `le monde` in `fr`. An unknown LANG prints `unknown language: LANG` to stderr, lists the known codes, and exits 2.
- **R-4** `hello --list` prints the known language codes, one per line, sorted.
- **R-5** `hello --shout ...` prints the same greeting in upper case (letters that have no upper case stay as they are).
- **R-6** Each language lives in its own module under `src/hello/langs/`, registered in one table, so adding a language touches one new file and one line.
