# UX for pages and tools that AI agents build

Notes for any agent that builds something Jim has to use: a review page, a checklist, a report, a tool. Read
before you build. Add to it when Jim points out a problem.

The test is not "does it work" but "would a person who has to do this 1,000 times enjoy it". Walk through the task
as Jim will, start to finish, before you hand it over.

## Put the next action where the person already is

- A button that ends a block of work goes at the end of that block, where the reader finishes, not only at the top.
  A "Mark file done" button at the head of a long list makes the person scroll back up after reading every row.
- If a header button is useful too (to skip a block), keep it, but the end-of-block one is the main one.
- Keyboard keys are a bonus, never the only fix.

(2026-12-18, the ReMoM rename review page.)

## Never move the page under the person

- Saving a choice must not redraw the whole list or reset the scroll position. Update the one row in place.
- Data arriving from the store (including the echo of the person's own save) patches what changed; it doesn't
  rebuild the page.
- When finishing a block moves the person on, take them to the start of the next block, not to the top of the page
  and not somewhere they have to scroll to find.

(2026-12-18: each save jumped the review page up, so Jim had to scroll back down to the next file.)

## Finished work leaves the to-do view

- Don't make the person tell done from not-done by looking. Done items leave the working list: on their own page or
  tab, or at least collapsed at the bottom. A separate page is best.
- The working list shows only what is left, with a count of what is left.
- Done work stays reachable (to reopen or check it), just not in the way.

(2026-12-18: done files stayed in the review list with only a small mark.)

## Other habits that follow from the same test

- Defaults should be the likely answer, so the person acts only where they disagree. Say what the default is.
- Things that need a decision come first and are counted until they are decided.
- Show progress as what is left, not only what is done.
- Choices save as they are made. Say where they are saved, and give a fallback (a Copy button) if saving can fail.
- Keep the person's place when they come back: the same item, the same filter.
