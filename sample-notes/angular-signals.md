# Angular Signals

A signal is a value that tells Angular when it changes. Create one with signal() and read it by calling it like a function.

A computed signal gets its value from other signals. Angular calculates it again only when one of those signals changes.

Use an effect for work outside the template, such as saving to local storage. Do not use an effect to copy one signal into another. Use computed for that.
