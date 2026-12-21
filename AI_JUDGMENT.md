> TEMPLATE. Replace every line with what REALLY happened to you. Reviewers (M7, 8 points) look for specific and honest. Delete this note.

### Where AI helped
- Example: Claude wrote the first cleaning script and the SQL for the 12 queries; I read every line before using it.
- Example: it suggested the sample-ratio check and the novelty-effect check for the experiment.
- Example: it drafted the Ask Zippto SQL guard; I added tests for it.

### How I checked it
- I recomputed Q10 (duplicates) and Q11 (UTC rows) a second way in pandas/Excel. They matched.
- I tested the pipeline on synthetic data with planted answers (`tests/`), then on the real data.
- I spot-checked 20 random orders by hand: timestamp to IST, night flag, margin.
- I compared Ask Zippto's SQL against my reference answers for all 12 questions.

### One place the AI was wrong (write YOUR real one)
- What it did: (describe the wrong output, for example: "it treated refunds as a column; in the real data they were negative rows, so it dropped them as duplicate order_ids").
- How I caught it: (the check that failed).
- The fix: (what you changed, and the test that now prevents it).
