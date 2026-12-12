Fonts of the web interface. They are served from here, so the game needs no internet.

  Barlow Condensed       700             titles and numbers
  Barlow Semi Condensed  400, 500, 600   interface text

Both belong to the Barlow family (Copyright 2017 The Barlow Project Authors,
https://github.com/jpt/barlow) and are licensed under the SIL Open Font License 1.1.
The two OFL-*.txt files are the licence texts of the original packages, unchanged.

Where the files come from: the "latin" woff2 files of the npm packages
@fontsource/barlow-condensed 5.3.1 and @fontsource/barlow-semi-condensed 5.3.1.
The downloaded tarballs matched the sha512 integrity published by the registry.
The latin subset covers Spanish: a e i o u, accents, n with tilde, the signs for
open questions and exclamations, the angle quotes and the ellipsis.

Bahnschrift is only named in the fallback stack of css/styles.css (a Windows system font,
used if these files fail to load); it is not bundled.
