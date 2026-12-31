# How to interpret a simulated visit

[中文](research-methodology.zh-CN.md) · [User guide](user-guide.md) · [Saturday Studio](../examples/studio/README.md) · [Technical reference](engineering/simulated-visits.md)

A simulated visit gives you a trace of one model operating under a particular profile, page, toolset and budget. Its best use is deciding which interaction to investigate with people next. Real demand, willingness to pay and conversion rates require real-world evidence.

## Start with an observable question

For the studio example, ask **Which visitors changed the supplied note themselves before trying to save a copy?** Specify the starting screen, the eligible visit types and the evidence you will accept before starting.

| What happened | What the evidence supports |
| --- | --- |
| The note contained text on arrival | A page supplied a template. |
| The visitor chose **Add packing list** | A preset was selected. Check the next frame for the resulting text change. |
| The visitor proposed an edit | A choice was recorded. A stale control, cancellation or forced final observation can prevent execution. |
| `edited` was recorded on **My note** | A nonempty replacement or append changed the field and matched readback. A retained prefix may be truncated. |
| `transfer_intent` was recorded on **Download note** | The visitor selected the download and the browser intercepted it. The file was never delivered by that step. |

The four studio indicators measure events individually. To answer the sequence question, open each visitor's `signals` in `assessment.json`. Look for a confirmed edit frame earlier than the download attempt **within that same visit**. Inspect the intervening frames for a clear, reset or rewrite. The assessment does not compute this sequence for you.

**Illustrative reading.** If frame 2 records only a preset and frame 3 records a download attempt, the visitor used prepared content. An edit in frame 2 followed by a download attempt in frame 3 would support a different observation. Neither sequence tells you why a person would keep the note. These frame numbers illustrate the rule and are not measured results.

## Keep the research question out of the visitor's instructions

| Role | Information available | Information withheld by the workflow |
| --- | --- | --- |
| Visitor | This person's supplied background, current screenshot, visible controls and recent observations from this visit | Operator rubric, study title, profile display name, other visits and source code |
| Browser executor | Current target, action, bindings, allowed operations and runtime state | Research criteria and review conclusions |
| Independent observer | One visit's projected trace, stop reason and output language | Original profile, evaluation criteria, screenshots and other visitors |
| Optional evaluator | After the group closes, the research question, mode, entry category, signals and one trace | Original profile, independent review and other visitors |

These are information boundaries between requests. Roles may share an underlying model. Training, model style and information in visible page text or a visitor's statements can still influence results. Never put a preferred outcome, a control label to find or a sample answer in a general profile. Keep the operator's question in `evaluation`.

## Compare one change at a time

1. **Define the decision.** For example, would making the meeting point visible on arrival help a newcomer plan the outing? Decide how to identify understanding, such as an accurate reference to the location in a later observation.
2. **Choose the population.** Keep general and situated visitors separate. Report assigned tasks as task execution. A declared return uses supplied prior knowledge. Exclude unclassified profiles from claims about first visits.
3. **Freeze the conditions.** Preserve the snapshot, local document digest, visitor instruction digest, provider and model settings, language, viewport, initial route, editing capability, budgets and indicator labels. For a page comparison, change only the page under test and record both versions.
4. **Replicate and vary order.** Run more than one trial per condition when authorized. Alternate which version is run first. Shared deadlines or call limits can leave later visitors pending. Review starting positions and budget consumption.
5. **Check the comparison yourself.** AlienQA pairs by name and checks profile, instruction, entry and criteria compatibility for paired signals. Also verify the actual page versions, provider, budget and device settings. Matching names alone cannot ensure comparable runs.

Enabling text editing changes both the action set and the visitor instructions. First hold the page fixed to study that change. Then hold editing fixed when comparing two pages. Use shared outcomes such as a download attempt across capability settings. An edit indicator is unavailable when editing is off.

## Count opportunities and outcomes separately

Each indicator counts once per visit. Use the report's frame links to inspect repeats and check whether the selected label was unique. A visible control provides an opportunity. It cannot prove that the visitor noticed it.

| Signal status | How to report it |
| --- | --- |
| `observed` | Evidence matched, possibly before a later interruption. Check the stop reason too. |
| `not_observed` | No qualifying action was recorded in a normally ended visit. A transfer or other intercept can itself end a visit. |
| `unavailable` | The specified label never appeared in a normally ended visit. Scrolling and recognition limits may matter. |
| `ambiguous` | Duplicate visible labels prevented unique attribution. |
| `incomplete` / `not_started` | Coverage ended early or never began. Give counts and reasons separately. |

For a label-free attempt indicator, there is no named-control visibility denominator. For labeled indicators, inspect `available_frames` and `ambiguous_frames`. Report counts by mode, how many visits started, how many reached an unambiguous opportunity, and how many recorded the action. Keep incomplete observations visible. Never substitute simulated visitors for unique humans in a conversion estimate.

## Write a useful finding

Record the page version, visitor type, observed sequence, frame numbers, counterexamples and an alternative explanation. Separate what the visitor said from what the executor verified. End with a small product change or a question for a real usability interview. Share only reviewed, synthetic evidence. The screenshot, labels and observations can reveal the underlying text.
