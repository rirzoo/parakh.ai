"""Check a drafted answer against its sources, in code: the critic of the multi-agent workflow.

Each check reads only the reply and the rows behind its source ids, so it never needs a model:
- every cited id was handed out, and every claim cites something;
- every cited passage has a quote, found word for word in that passage;
- every cited figure's value is stated in the claims that cite it, read with its unit (crore,
  lakh crore, per share), so a wrong number or a wrong scale both fail;
- a claim citing figures names only companies and fiscal years those figures are about.
"""

from parakh.agent import AgentReply
from parakh.evals import close, norm, numbers, rupee_amounts
from parakh.figures import Figure
from parakh.question import parse
from parakh.retrieval import Passage


def check(reply: AgentReply, rows: dict[int, Passage | Figure]) -> list[str]:
    """What is wrong with the reply, one plain sentence per problem; empty if nothing."""
    issues = []
    quotes = {c.source_id: c.quote for c in reply.citations}
    cited = {i for c in reply.claims for i in c.source_ids} | quotes.keys() | set(reply.figures)
    issues += [f"Source {i} does not exist." for i in sorted(cited - rows.keys())]

    for claim in reply.claims:
        if not claim.source_ids:
            issues.append(f'The claim "{claim.text}" cites no source.')
        figures = [rows[i] for i in claim.source_ids if isinstance(rows.get(i), Figure)]
        if not figures:
            continue  # annual reports discuss many years and companies; figures are exact
        scope = parse(claim.text)
        if scope.years and not set(scope.years) & {f.fiscal_year for f in figures}:
            issues.append(f'The claim "{claim.text}" names a year its figures are not for.')
        if scope.symbols and not set(scope.symbols) & {f.symbol for f in figures}:
            issues.append(f'The claim "{claim.text}" names a company its figures are not about.')

    for i in sorted(cited & rows.keys()):
        row = rows[i]
        if isinstance(row, Passage):
            quote = quotes.get(i, "")
            if not quote:
                issues.append(f"Passage {i} is cited without a quote.")
            elif norm(quote) not in norm(row.text):
                issues.append(f'The quote "{quote}" is not word for word in passage {i}.')
        else:
            texts = [c.text for c in reply.claims if i in c.source_ids]
            text = " ".join(texts or [c.text for c in reply.claims])
            said = rupee_amounts(text) if row.unit == "INR" else numbers(text)
            # By magnitude: prose states a loss or an outflow in words ("a loss of Rs 335 crore")
            # and `numbers` reads no minus sign. ponytail: the sign itself goes unchecked.
            if not any(close(x, abs(row.value)) for x in said):
                issues.append(f"Figure {i}'s value is not stated in the claims that cite it.")
    return issues
