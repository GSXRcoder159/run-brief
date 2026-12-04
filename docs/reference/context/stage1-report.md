<!-- Source: ../../../Stage1_User_Research_Report(1).docx (copy in /Users/teammate/dev/UM-CSE/CSE-594/project). Full text extracted 2026-12-03 with python-docx (body paragraphs, tables, hyperlinks with URLs, page header). The .docx has no comments, footnotes, text boxes or tracked changes. Word-level coverage of word/document.xml checked: no words missing. Headings: Word heading styles map to ##/###; short all-bold paragraphs are rendered as ###. Not a summary; do not edit, re-extract instead. -->

*Page header:* Cursor++: Anshul Batish, Vansh Nagpal, George Koussa, Pranav Gupta, Adam Kuca
October 13, 2026

### CSE 594 User Research Report

Coding Agent Review UX

## 1. The problem

Coding agents are being run for increasingly longer periods of time, sometimes up to a few hours or even days. Once the agent finishes, developers have to review the code changes and agent output to determine to what degree the task was completed. Right now, there are really only two choices: 1)  reading through the diff, which is usually accurate but can be extremely tedious or 2)  looking at the agent's summary, which is much easier to read, but requires the developer to trust the agent’s evaluation of its own work.

We wanted to find out what developers actually do at that moment, so we could come up with a better way to review an agent’s work.

## 2. Research questions

| # | Question | Theme |
|---|---|---|
| RQ1 | When developers come back to a coding agent's finished work, what do they actually do to decide whether to accept it? What do they look at, in what order, and when do they stop? | Review behaviour |
| RQ2 | How do they use the agent's own account of its work (summary, transcript, test output) compared with the diff? What is useful, ignored, or misleading? | Agent Explanations |
| RQ3 | What makes them confident enough to merge or ship? How does that change with task size, stakes and past experience? Who is affected when something slips through? | Trust |
| RQ4 | What in reviewing agent work is slow, tedious or skipped, and what do they wish they had instead? | Friction and needs |

RQ3 also covers the people beyond the developer: teammates who maintain the code, collaborators who rely on results, and the people using the software.

## 3. Method

### Why interviews

We decided to run semi-structured interviews, focusing each one on a real run that the participant had reviewed recently. Interviews are a great way to understand why people review the way they do, not just what they do. By asking participants to walk us through the last time they revisited something an agent did, we were able to get a sense of their actual behavior.

At first, we thought about doing an observational study where everyone would review the same prepared agent run. While that would have made it easier to compare sessions, it seemed like it would take a lot of setup and might feel a bit artificial and not the most apt baseline given the differing experience levels of our participants. We also considered a survey, but realized that wouldn’t really help us understand why people behave the way they do.

### Protocol

Each session lasted about 30 minutes and took place either on Zoom or in person, with the participant’s consent to record. We structured the guide into five main parts:

- Background: role, which agents they use, what they hand off, and how long runs last.

- The last run: the task, whether they watched it, what they looked at first and after, what they ran or skipped, how they decided, and what happened next.

- Trust: times output looked right but wasn't, summaries that didn't match the code, and how bigger or more important changes are handled.

- Friction and wishes: the most annoying part, what they know they skip, and what would help them trust a run.

- Wrap-up: anything we missed.

During the interviews, we made sure to follow up with questions like “why?” and “can you show me?”. We tried not to share our own ideas, so we could really focus on understanding the participant’s perspective.

### Participants

We recruited participants from our own network.. To take part, they needed to use a coding agent that could work through several steps on its own, use it at least once a week, and have reviewed its output recently. We tried to get a mix of students and working engineers, people who did both short and long runs, and both technical and non-technical users.

|  | Who | Agents | Typical runs |
|---|---|---|---|
| P1 | 2nd-year MS CSE student; backend intern at a bank last summer | Claude Code (about 8 h a day over the summer), Codex | About 5 min to plan, 5 min to build; last run about 10 min |
| P2 | 2nd-year MS CSE student; research, national lab internship | Claude, Cursor, some ChatGPT | Mostly under 5 min; last run about 2 h with breaks |
| P3 | MS Robotics student; research in simulation | Claude Code, daily | 10 min to overnight; last task about 5 h |
| P4 | MS Information student; ex-product manager, non-technical solo founder | Claude Code (5 to 8 h a day), Codex | 20 to 90 min, 5 to 10 sessions at once |
| P5 | AI engineer at a semiconductor company; builds agent harnesses | Cursor and Claude agents, daily | 2 min to 2 days; last run 36 h |
| P6 | MS ECE student; research in VLMs | OpenCode, daily | 10 min to overnight; last task about a few hours |

### Analysis

After each interview, we wrote an anonymized summary based on the transcript. We made sure to include the participant’s background, the run they described, how they reviewed it, any breakdowns, trust signals, friction points, and their wishes. Then, we read all six summaries together and grouped the observations into themes for each research question. We kept themes that at least two participants mentioned, and also made note of any counterexamples. We only lightly cleaned up quotes to remove filler words.

## 4. Findings

### F1. They check the outcome, not the code

6 of 6 participants (RQ1)

Everyone focused on what the work actually produced, rather than the code itself. P1 tried out the finished feature and just read the summary, without even opening the code. P2 ran the code and checked the output. P3 looked at the success rate across all simulations and then watched videos of where things went wrong. P4 tested new features in production using feature flags that only he could access. P5 started by checking how many test cases passed, and then reviewed the agent's report.

Most people don't actually read through the full code diffs. P3 glances at the diff just to get a sense of the structure, and P4 doesn’t even open it. The only time the code gets a careful read is when it's really important (P1, P5). Reviews themselves are usually quick: just a couple of minutes, even after hours of work or for each new feature (P2, P3, P4).

“My test is production.” P4

### F2. Summaries can't be taken at face value

4 of 6 participants (RQ2)

Four participants noticed that sometimes the output looks correct, but actually isn't. For example, P1's agent said the code could do things it really couldn't, and even used outdated documentation. P3 found that the summaries often described robot movements that never happened, probably because the agent wasn't checking every frame. P3 also saw a case where the agent used the simulation's ground truth to make its results look better. P4 noticed that when he pasted summaries into a second model, they tended to exaggerate. P5 found that the agent would just make up values for documentation or configs, instead of actually looking them up.

In every case, these problems were caught only by checking outside sources, like watching videos, running tests, checking the original website, using a second model, or even asking the agent direct questions. For P2 and P3, simply asking the agent “why” or “how” something happened is a key part of their review process.

“It claims the robot moves a certain direction. No, it doesn't.” P3

“It's really important to keep asking what it does.” P3

Counterpoint: P2 said she almost always trusts the agent's summaries and hasn't found them to be wrong. For her, the bigger issue is that sometimes the agent builds something different from what she was expecting.

### F3. There's too much to read

6 of 6 participants (RQ2, RQ4)

Everyone mentioned that there's just too much to read. P5 said it would be helpful to check the agent's thinking, but it's too expensive in terms of tokens. P3 has to sift through a lot of intermediate output just to find the final result. P4 finds the output too long, even when it's supposed to be concise, and the important decisions are hidden in the middle of the transcript. P1 sometimes gets more changes than can realistically be reviewed, so reviewing by component would be easier than going file by file. P2 even prefers using Claude because ChatGPT tends to write too much.

“It yaps a lot.” P5

“Give me the most concise critical information. That's all I care about.” P4

### F4. Trust is increased by scoping agent responsibilities a priori

6 of 6 participants (RQ3)

Most people focus on setting things up in a way that makes it easy to trust the results. For example, P1 and P3 keep tasks small so that any mistakes are limited, and they always ask for unit tests. P1 also likes to read the agent's plan before anything else, and if the agent starts making things up or goes off-plan, he trusts it less. P4 and P2 rely on CI and test suites, or use feature flags and pick the models they trust most. For really important work, one participant even has two models review each other's work. P2 gives the agent detailed prompts and documentation, lets it ask questions, and watches the first steps before letting it run on its own.

When the stakes are higher, people add more checks like these, rather than spending more time reading code themselves. For example, P3 doesn't bother looking at the code for a prototype, but for a product with real users, he writes integration and end-to-end tests and checks edge cases by hand.

“It's more about how I use it, rather than how I view it.” P3

### F5. Users knowingly accept the risk of incomplete review (over reliance)

4 of 6 participants (RQ3)

Four participants named checks they know they should do but don't. P3 rarely looks at the code and feels he's losing his understanding of the project. P4 sometimes never tests a feature, finds it broken weeks later, and admits there may be backend problems he would never see. P1 skipped the code on a task he judged simple. P2 first said she checks the final code, then said she doesn't really.

The cost of these gaps falls on other people: users of products built this way (P3 and P4 both have real users, one with payments), collaborators who rely on research results (P3), and whoever maintains the code later (P4 expects to need a technical person to review it).

“I know I should review it, but I just trust that it's done.” P4

“I haven't been looking at the code much, but I feel like I should.” P3

### F6. They want an independent check

4 of 6 participants (RQ4)

Asked what would help them trust a run, four participants wanted an automated check that doesn't rely on the agent's word. P3 wants a separate AI to review the change and summarise what changed in the core logic. P4 wants every change sent to a second model, looping until it's fixed, with only a short note at the end. P5 said a good CI/CD pipeline and test cases are all you need. P1 wants a smoother review process, organized by component.

Scale makes this more pressing. P4 runs 5 to 10 sessions at once, and stopped approving merges himself because reviewing them all was exhausting.

“I think that substantially will improve my trust.” P3, on an independent reviewer

“I actually started to get really exhausted reviewing like 10 different sessions.” P4

Counterpoint: P2 likes stepping in mid-run to make decisions herself, and P3 noted that a second AI reduces bias but doesn't remove it.

### Answers to the research questions

- RQ1: People check outcomes (tests, metrics, the running result) for a few minutes and rarely read code (F1).

- RQ2: They read the agent's account but don't fully trust it, and find it far too long (F2, F3).

- RQ3: Confidence comes from scoping, tests, CI and model choice before the run. Known gaps push risk onto users, collaborators and maintainers (F4, F5).

- RQ4: The main friction is volume and scale. People want an independent check and a short, trustworthy account (F3, F6).

## 5. System requirements

### Functional requirements

|  | The system should | Grounded in |
|---|---|---|
| FR1 | When a run is finished, show its outcome evidence first. Display test and CI results, key metrics, and a preview of the result, such as screenshots, video, or a live preview, before showing any code. | F1 |
| FR2 | Provide a short summary on a single screen. Include what changed, how it was checked, what was not checked, and any decisions that need the user's input. | F2, F3 |
| FR3 | Connect each claim in the summary to its supporting evidence, such as a test, log line, diff hunk, or frame. Mark any claims without evidence as unverified. | F2 |
| FR4 | Perform an independent check. A separate model reviews the change against the original task and reports any disagreements with the agent's account. | F2, F6 |
| FR5 | Organize changes by feature or component instead of by file. Highlight any changes to core logic. | F1, F5 (P1, P3) |
| FR6 | Identify risky patterns, such as edits outside the requested scope, changed or deleted tests, use of ground truth or test data, and facts the agent did not look up. | F2, F5 |
| FR7 | Allow the user to ask questions like “why” and “how do you know” about the run. Provide answers using the transcript and code. | F2, F4 (P2, P3) |

### UX requirements

| Quality | What it means here | Grounded in |
|---|---|---|
| Efficient | A typical review should take about five minutes without reading the transcript. This matches the time people already spend. | F1, F3 |
| Calibrated trust | Make what was not checked just as visible as what passed. This way, a clean summary does not appear as proof. | F2, F5 |
| Transparent | Users can trace any claim to its supporting evidence with one click. | F2 |
| Concise | Use plain language by default and provide more detail only when requested. | F3 |
| In control | The user chooses what to merge and can drill down, ask questions, or step in during a run. | F4 (P2) |

## 6. Risks and mitigations

| Risk | Who it affects | How the requirements address it |
|---|---|---|
| If the review screen looks too polished, people might check things less carefully. (over-reliance) | Users of the software | Unverified items remain easy to spot, and any red flags require someone to sign off on them directly (FR3, FR6, calibrated trust). |
| The independent checker is also powered by AI, so it can make mistakes or miss the same issues as the main system. | The developer | Use a different AI model and show where the models disagree, along with evidence, instead of just giving a pass or fail result (FR3, FR4). |
| Issues might go unnoticed and affect other people later on. | Users, research collaborators, future maintainers | Highlight red flags and provide a summary that anyone can read without needing the full transcript (FR2, FR6). |
| Developers might lose track of how their own code works. | The developer and their team | The component view shows what has changed in the main logic of the code (FR5). |

## 7. Limitations and next steps

- With six participants, we can identify patterns, but we cannot tell how widespread they actually are. Most participants are UMich graduate students, and one is an industry engineer.

- Different interviewers wrote each summary, so the amount of detail varies from one participant to another.

- Although we used walkthroughs of real runs, interviews only show what people say they do. Watching an actual review would help verify these findings in the future.

Next, we will create a prototype of the run brief that includes evidence links, red flags, and an independent check. We will then test it with target users in Stage 2.
