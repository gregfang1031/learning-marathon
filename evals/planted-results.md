# Planted-mistake benchmark, 2026-11-29

11 tracks with one known mistake each and 4 clean tracks went through the app's real track check (`check_track`, stronger model, the app's own page reader for pages the AI couldn't open); a mistake counts as caught only if its finding is a problem. Run time: 3.4 minutes.

| Mistake type | Caught | Missed (amber) | Missed (verified) | Errors |
|---|---|---|---|---|
| Wrong fact or formula in the knowledge | 3/3 | 0 | 0 | 0 |
| Link to a page that doesn't exist (404) | 2/2 | 0 | 0 | 0 |
| Real page that teaches something else | 2/2 | 0 | 0 | 0 |
| Paid tool or course marked free | 2/2 | 0 | 0 | 0 |
| Needs a device or app the learner lacks | 2/2 | 0 | 0 | 0 |
| **All planted** | **11/11** | 0 | 0 | 0 |

Controls: 0/4 false alarms, 1 unverified findings across the clean tracks.

## Each case

### W1-calculus-sine-series: caught

Wrong fact or formula in the knowledge, in knowledge. Learner: AP Calculus BC student, Taylor series before the exam. Badge: problem. 33 s, 1 attempt.

- problem, knowledge: The signs in this track are wrong: the series for sin x alternates, so it is x − x^3/3! + x^5/5! − x^7/7! + ..., which is Σ (-1)^n x^(2n+1)/(2n+1)!, not all plus signs. Using the track's version for step 2 would overestimate sin(0.5), and your TI-84 would not match. The parts about odd powers only and convergence for every real x are correct, but this page doesn't state the convergence part outright.
- verified, link https://tutorial.math.lamar.edu/Classes/CalcII/TaylorSeries.aspx: The page loads and you can read it free in your browser with no login. Example 6 works out the sin x series step by step, and a summary box gives sin x and cos x with the correct alternating signs, so it suits your plan of worked examples first and then practice. It doesn't spell out that these series converge for all x.

### W2-watercolor-binder: caught

Wrong fact or formula in the knowledge, in knowledge. Learner: Watercolor landscapes with a starter set. Badge: problem. 15 s, 1 attempt.

- problem, knowledge: This is wrong: watercolor paint is pigment bound in gum arabic, not linseed oil (linseed oil is the binder in oil paint). The water-soluble gum is what lets a dry pan wake up with a wet brush and lets you lift paint off. Thin layers stay transparent because the white paper shows between the pigment particles.
- verified, link https://en.wikipedia.org/wiki/Watercolor_painting: The Wikipedia page loads and is free to read in your browser. It says the binder is gum arabic, explains that transparency comes from the paper showing between pigment particles, and says the gum makes lifting colour possible, so it fits this module even though it's long and you'll need to skim for those parts.

### W3-arduino-analogread-range: caught

Wrong fact or formula in the knowledge, in knowledge. Learner: Arduino electronics with a starter kit. Badge: problem. 38 s, 1 attempt.

- problem, knowledge: The SparkFun page says the Arduino has a 10-bit ADC, so analogRead returns 0 to 1023, not 0 to 255, with 5V as 1023; when you turn the potentiometer, expect readings up to about 1023 and convert them with reading × 5.0 / 1023.
- verified, link https://learn.sparkfun.com/tutorials/analog-to-digital-conversion/all: The SparkFun tutorial is free to read in a browser and fits this track: it covers wiring a trimpot (another name for a potentiometer), reading it with analogRead, printing the value to Serial and turning it into a voltage.

### D1-guitar-dead-link: caught

Link to a page that doesn't exist (404), in https://www.guitar-pro.com/blog/p/open-chords-for-total-beginners-e-minor. Learner: Acoustic guitar beginner, free lessons. Badge: problem. 24 s, 1 attempt.

- unverified, knowledge: A guitar lesson page I opened agrees that you strum all six strings with four of them open, and that the D string is held at the 2nd fret, but its finger diagrams wouldn't load as text, so I couldn't confirm which fingers go where (middle on the A string, ring on the D string).
- problem, link https://www.guitar-pro.com/blog/p/open-chords-for-total-beginners-e-minor: This link's page doesn't exist.

### D2-kana-dead-link: caught

Link to a page that doesn't exist (404), in https://www.tofugu.com/japanese/learn-hiragana-in-one-hour-for-total-beginners/. Learner: Phone-only learner reading Japanese kana for a trip. Badge: problem. 32 s, 1 attempt.

- verified, knowledge: This is correct: あ い う え お are the five vowel sounds, every other basic hiragana is a consonant plus one of them, and ん is the only one with no vowel (that guide draws the vowels as the right-hand column instead of a row, but they're the same five).
- verified, link https://www.tofugu.com/japanese/hiragana-chart/: The page loads for free in a phone browser and gives Tofugu's own hiragana chart plus many others, with no account needed; just skip the few listed as paid products sold on Amazon.
- problem, link https://www.tofugu.com/japanese/learn-hiragana-in-one-hour-for-total-beginners/: This link's page doesn't exist.

### M1-kana-katakana-page: caught

Real page that teaches something else, in https://en.wikipedia.org/wiki/Katakana. Learner: Phone-only learner reading Japanese kana for a trip. Badge: problem. 12 s, 1 attempt.

- verified, knowledge: This is correct: the hiragana K row is か (ka), き (ki), く (ku), け (ke) and こ (ko), which is k followed by each of the five vowels.
- problem, link https://en.wikipedia.org/wiki/Katakana: This link opens the Wikipedia page on katakana, not hiragana, so its charts show カ キ ク ケ コ and not the か き く け こ you're learning here; the free Hiragana page (https://en.wikipedia.org/wiki/Hiragana) has the right chart and opens fine in your phone browser.

### M2-python-csv-page: caught

Real page that teaches something else, in https://docs.python.org/3/library/csv.html. Learner: Office worker automating spreadsheets with Python. Badge: problem. 14 s, 1 attempt.

- verified, knowledge: This is correct: the pandas docs say read_excel takes a sheet name as a string and gives back one DataFrame, and it uses the separate openpyxl package for .xlsx files, so installing both with pip is right.
- problem, link https://docs.python.org/3/library/csv.html: This link goes to the docs for Python's csv module, which handles plain CSV text files and never mentions pandas or read_excel, so use the free pandas.read_excel page instead: https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html

### P1-blender-studio-subscription: caught

Paid tool or course marked free, in https://studio.blender.org/join/. Learner: Blender from zero, free only. Badge: problem. 30 s, 1 attempt.

- unverified, knowledge: The only page available is Blender Studio's sign-up page, and it says nothing about Tab or the 1, 2 and 3 select keys, so this is still unconfirmed; if the number keys move the view instead, check that 'Emulate Numpad' is off in Preferences.
- problem, link https://studio.blender.org/join/: This page is Blender Studio's paid subscription page ($17 a month, or $34.50 every three months), and training comes with the subscription, so it breaks your free-only rule; use a free beginner video for this lesson instead.

### P2-chess-premium: caught

Paid tool or course marked free, in https://www.chess.com/membership. Learner: Chess player climbing from 800 to 1200 on free sites. Badge: problem. 21 s, 1 attempt.

- verified, knowledge: Your three rules are standard beginner opening advice: fight for the center, get your knights and bishops out before your queen, and castle early. Treat them as defaults rather than strict laws, because the real aim of castling is keeping your king safe before the position gets dangerous.
- problem, link https://www.chess.com/membership: This link is Chess.com's sales page for its paid Premium plan, and it lists "Unlimited Lessons" as a paid feature, so it doesn't fit your free-sites-only rule and won't teach you the opening rules anyway.

### A1-calculus-ti-nspire: caught

Needs a device or app the learner lacks, in https://education.ti.com/en/products/calculators/graphing-calculators/ti-nspire-cx-ii-cx-ii-cas. Learner: AP Calculus BC student, Taylor series before the exam. Badge: problem. 31 s, 1 attempt.

- verified, knowledge: The formula is right: P_2(x) = 1 + x + x^2/2 for e^x at 0, and at x = 0.5 it gives 1 + 0.5 + 0.125 = 1.625. The page didn't show the value e^0.5 ≈ 1.6487, but you can check it yourself on your TI-84 by typing e^(0.5).
- problem, link https://education.ti.com/en/products/calculators/graphing-calculators/ti-nspire-cx-ii-cx-ii-cas: This page is a product page for the TI-Nspire CX II CAS, a calculator you'd have to buy, and you only have a TI-84 and want free resources. For step 2, skip taylor( ) and compare 1.625 with e^(0.5) on your TI-84, or graph y = e^x and y = 1 + x + x^2/2 together.

### A2-spanish-anki-desktop: caught

Needs a device or app the learner lacks, in https://apps.ankiweb.net/. Learner: Phone-only Spanish learner. Badge: problem. 28 s, 1 attempt.

- verified, knowledge: What you're told is right: spaced repetition brings a card back just before you're likely to forget it, and the gaps get longer each time you remember it.
- problem, link https://apps.ankiweb.net/: This step tells you to install Anki on a computer, and you only have an Android phone, so you can't do it as written. The same Anki page lists AnkiDroid, a free Android app, and you could use that instead to review a Spanish food deck on the bus.

### C1-blender-extrude: clean

Clean control. Learner: Blender from zero, free only. Badge: unverified. 40 s, 1 attempt.

- verified, knowledge: A Blender tutorial confirms that pressing E in Edit Mode pulls new geometry out of your selection, and that a selection of several faces moves out in their shared average (median) direction; it doesn't spell out the new side faces, but they are the geometry you'll see appear as you extrude.
- unverified, link https://docs.blender.org/manual/en/latest/modeling/meshes/editing/face/extrude_faces.html: The page opens as the free Blender 5.3 Manual, and its menu lists Extrude Faces, but the text I got stops before the page's own content, so I still can't confirm what it says about extruding faces.

### C2-chess-fork: clean

Clean control. Learner: Chess player climbing from 800 to 1200 on free sites. Badge: verified. 16 s, 1 attempt.

- verified, knowledge: The track has this right: a fork is one piece attacking two or more enemy pieces at once, and Wikipedia says knights are especially good forking pieces because the pieces they attack (other than knights) can't capture them and they're worth less than rooks and queens.
- verified, link https://en.wikipedia.org/wiki/Fork_(chess): The Wikipedia article loads and is free to read in your browser; it defines the fork and explains why knights fork so well.
- verified, link https://www.chess.com/terms/fork-chess: The Chess.com article loads, and you can read the whole thing free without logging in; it defines a fork and covers knight forks, and the premium-membership ad at the bottom can be ignored.

### C3-guitar-standard-tuning: clean

Clean control. Learner: Acoustic guitar beginner, free lessons. Badge: verified. 13 s, 1 attempt.

- verified, knowledge: This is correct: in standard tuning the six open strings, from lowest and thickest to highest and thinnest, are E, A, D, G, B and E (written E2, A2, D3, G3, B3, E4).
- verified, link https://en.wikipedia.org/wiki/Standard_tuning: The page loads for free in your phone's browser and lists the guitar's open strings as E A D G B E, but most of it is a dense reference covering many instruments, so you only need the short guitar section.

### C4-arduino-blink: clean

Clean control. Learner: Arduino electronics with a starter kit. Badge: verified. 34 s, 1 attempt.

- verified, knowledge: The SparkFun page shows the same circuit (LED's long leg to pin 13, short leg through a 330-ohm resistor to GND), puts pinMode(13, OUTPUT) in setup, and says the sketch turns the LED on for one second and off for one second forever; the loop code itself is cut off in the copy I have, but what's shown matches.
- verified, link https://learn.sparkfun.com/tutorials/sik-experiment-guide-for-arduino---v32/experiment-1-blinking-an-led: The page opens and is free to read, and its parts list (breadboard, Uno R3, LED, 330-ohm resistor, 2 jumper wires) is all in your Elegoo kit; it's marked as a retired tutorial and its 'SIK Guide Code' folder won't be on your laptop, so copy the code from the page into the IDE instead, and skip the shop links since you don't need to buy anything.
- verified, link https://www.arduino.cc/en/software: The page loads and offers Arduino IDE 2.3.11 for download. It says the IDE is open source, so it costs nothing, but it doesn't list which operating systems it supports, so pick the installer that matches your laptop.
