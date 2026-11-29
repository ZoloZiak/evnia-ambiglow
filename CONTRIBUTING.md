# Contributing

Thanks for improving Evnia Ambiglow.

## Freedom to experiment

You can fork the repository, modify it, run it, reverse-engineer the monitor protocol, adapt it to another monitor, build your own tools, and publish derivative work under the GNU GPLv3 (or any later version) in `LICENSE`.

The GPL gives you the legal freedom to experiment and redistribute modified versions. If you distribute a modified version, preserve the license and provide the corresponding source code as required by the GPL.

## Upstream-first rule

If your change works, please send it back here as a pull request. This is the project's explicit upstream rule: monitor support, capture fixes, performance improvements, calibration data, and other useful changes belong in the shared codebase rather than disappearing into private forks.

A GPL license cannot technically force somebody to open a pull request to this specific repository. It does guarantee the source-code freedoms. The pull-request requirement is the project's contribution covenant, while `main` is protected so accepted changes enter through review rather than direct pushes.

## Getting changes into the main project

The `main` branch is protected. Changes intended for this repository must arrive through a **pull request**. Direct pushes to `main` are disabled, including for administrators.

1. Fork the repository.
2. Create a focused branch from `main`.
3. Make the change and add or update tests.
4. Run the test suite locally:

   ```bat
   python -m unittest discover -s tests -v
   python -m compileall -q evnia_ambiglow tests
   ```

5. Push your branch to your fork.
6. Open a pull request against `ZoloZiak/evnia-ambiglow:main`.

Useful improvements include:

- support for other monitor models,
- support for more Windows capture backends,
- better color-management providers,
- calibration data for other Evnia hardware revisions,
- lower-latency processing,
- installer and packaging work,
- bug fixes backed by reproducible tests.

Please explain the hardware, Windows version, monitor firmware, and reproduction steps when a change touches USB or capture behavior. Do not include personal paths, captured screens, credentials, or proprietary monitor software in commits.

## Review standard

A pull request should keep the app honest: unsupported hardware and unavailable providers must report a useful status rather than pretending to work. Changes to LED ordering or the WinUSB protocol need tests and a short explanation of the physical or protocol evidence behind them.

The maintainer may adapt, reject, or request changes to a pull request. A pull request is the contribution channel, not a promise that every patch will be merged.
