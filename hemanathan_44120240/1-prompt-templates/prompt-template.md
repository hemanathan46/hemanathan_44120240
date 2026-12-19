# Prompt 01: Explain the Stock Market

**Task:** Get a simple explanation of how the stock market works for a first-year student.

## Weak prompt (before)
```text
explain about stock market
```

## Improved prompt (after)
```text
ROLE: you are finance lecture teaching first-year student.
TASK: explain how the stock market works
CONTEXT: students are 18 to 19 years old have never invested they know basic percentages.
INSTRUCTIONS / CONSTRAINTS: maximum 150 words explain every words in simple finance term. dont give investment advice or name of the stocks to buy
FORMAT / AUDIENCE / TONE: one short paragraph , then 4 bullet point(share,exchange,buyer and seller)
```

## Scores (1 to 5)
| Tool | Version | Relevance | Format | Tone | Accuracy |
|------|---------|-----------|--------|------|----------|
| ChatGPT | before | 3 | 2 | 4 | 5 |
| ChatGPT | after | 4 | 5 | 5 | 5 |
| Gemini | before | 3 | 2 | 4 | 5 |
| Gemini | after | 5 | 5 | 5 | 5 |
| Claude | before | 3 | 2 | 4 | 5 |
| Claude | after | 5 | 5 | 5 | 5 |
| Copilot | before | 3 | 2 | 4 | 5 |
| Copilot | after | 4 | 5 | 5 | 5 |

## Failure observed
With the weak prompt, all four tools generated long, multi-heading beginner guides well over 150 words instead of a focused summary, and ChatGPT used a specific company name (Apple) as an example.

## Change made
Added a lecturer role, target student context (age 18–19 with basic percentage knowledge), a 150-word limit, a ban on stock names or investment advice, and a strict structure of one short paragraph followed by four specific bullet points.

## Result after change
Improved

## Honest conclusion
Adding role, audience context, length limits, and exact output formatting transformed generic textbook-style answers into concise, classroom-ready explanations across ChatGPT, Gemini, Claude, and Copilot, with Claude and Gemini best incorporating the percentage context.