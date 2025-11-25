# Smart Task Analyzer

Mini-application that scores and prioritizes tasks based on urgency, impact, effort, and dependency pressure. Includes a Django REST backend plus a lightweight HTML/CSS/JS dashboard for interacting with the scoring engine.

## Tech Stack
- Python 3.13, Django 4.2, Django REST Framework, django-cors-headers
- Vanilla HTML, CSS, and JavaScript (no build tooling)

## Project Structure
```
task-analyzer/
├── backend/               # Django project
│   ├── manage.py
│   ├── requirements.txt
│   ├── task_analyzer/     # settings + urls
│   └── tasks/             # scoring engine + APIs + tests
└── frontend/              # Standalone UI assets
    ├── index.html
    ├── styles.css
    └── script.js
```

## Getting Started
1. **Backend**
   ```bash
   cd backend
   python -m venv .venv
   .venv\Scripts\activate            # PowerShell
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py runserver
   ```
2. **Frontend**
   ```bash
   cd frontend
   python -m http.server 5173        # or any static file server
   ```
   Open `http://localhost:5173` (or the port you choose). The UI lets you add tasks manually or paste JSON, pick a strategy, call `/api/tasks/analyze/`, and fetch the last suggestions via `/api/tasks/suggest/`.

### API Endpoints
- `POST /api/tasks/analyze/`
  ```json
  {
    "strategy": "smart",        // fast | impact | deadline also available
    "tasks": [
      {
        "id": "fix-login",
        "title": "Fix login bug",
        "due_date": "2025-11-30",
        "estimated_hours": 3,
        "importance": 8,
        "dependencies": []
      }
    ]
  }
  ```
  Returns sorted tasks with scores, explanations, and priority bands. The validated payload is cached in memory so that suggestion requests have a working set to reference.

- `GET /api/tasks/suggest/?strategy=deadline`

  Re-scores the most recent task set (from `analyze`) using the requested strategy and returns the top three picks for “today”. If no tasks have been analyzed yet, a helpful 400 response is returned. This short-lived cache keeps the service stateless while still meeting the endpoint requirement; persisting tasks in a database would be a natural next step.

## Algorithm Explanation (≈350 words)
Every task is evaluated across four dimensions—urgency, importance, effort, and dependency pressure. Each dimension produces a normalized component between 0 and 1, and strategies adjust the weight assigned to each component, making the algorithm easy to reason about and tune.

**Urgency** compares the due date to the current date (timezone-aware via Django utilities). Tasks due today or in the past receive the maximum urgency score. Tasks up to thirty days out linearly decay toward 0.1, capturing the intuition that deadlines in the distant future should not dominate the queue. Missing due dates are treated as low (0.4) urgency to encourage explicit timelines without fully hiding the work. This linear decay keeps the implementation simple while still modeling diminishing urgency pressure.

**Importance** is a straight 1–10 rating, normalized by dividing by 10 but clamped to `[0.1, 1]` so that critically low ratings still have minimal but non-zero influence. **Effort** rewards quick wins by inverting the hour estimate: a 0-hour task is 1.0, while anything ≥16 hours bottoms out at 0.05. This creates a clear separation between “fast wins” and “projects” without requiring precise estimates. **Dependency pressure** measures how many tasks will be unblocked if the current task is completed. A reverse adjacency map is built to count dependents (direct + indirect) using memoized depth-first traversal. The count is normalized by the total number of tasks so that dependency-heavy work in smaller backlogs still gets a meaningful boost.

Strategies tailor the weights without changing the underlying math:
- **Fastest Wins** favors effort (45%) to surface quick victories and maintain momentum.
- **High Impact** devotes 55% to importance for stakeholder-driven prioritization.
- **Deadline Driven** leans 55% toward urgency, useful for release crunches or SLA work.
- **Smart Balance** is the default, evenly splitting between urgency and importance while still considering the other two factors (15% each). The presets live in a single dictionary, making future strategy additions trivial.

Before scoring, the engine validates uniqueness, raises on unknown dependency references, and performs cycle detection with a DFS guard—ensuring the “dependency pressure” signal is trustworthy. Each scored task returns its component breakdown, overall score (rounded to three decimals), a qualitative band (High/Medium/Low), and a short explanation summarizing the dominant factors (e.g., “Due soon; High importance; Unblocks 2 task(s)”). Explanations are built from heuristics on the component scores so they stay aligned with the math.

Finally, the sorted list powers both API endpoints. `/analyze/` surfaces the full ranking, while `/suggest/` re-scores the last analyzed set with the requested strategy and clips it to three tasks—the cognitive sweet spot for “what should I do next?”. Because the scoring function is deterministic and side-effect free, all higher-level behavior (caching, front-end hints, unit tests) can compose on top without modifying the core math.

## Design Decisions
- **In-memory suggestion cache**: Keeps the API stateless yet satisfies the GET suggestion requirement without introducing persistence (documented as an assumption).
- **Strategy presets**: Encoded in a single dictionary so adding future strategies is trivial.
- **Pure algorithm module**: `tasks/scoring.py` holds all reusable logic, enabling focused unit tests.
- **CORS enabled**: Frontend can run from any static host without proxying through Django.

## Testing
`python manage.py test` exercises at least three scoring behaviors: overdue urgency boost, low-effort preference in the “Fastest Wins” strategy, and cycle detection failures.

## Time Breakdown (approx.)
- Algorithm research + scoring implementation: 1 hr 15 min
- API endpoints + validation + CORS: 45 min
- Frontend UI + UX polish: 1 hr 15 min
- Testing + documentation + cleanup: 45 min

## Bonus Challenges
None attempted due to timeboxing. Dependency cycle detection was prioritized because it directly supports the scoring reliability metric.

## Future Improvements
- Persist tasks per user and allow authenticated multi-session access.
- Add visualizations (dependency graph, Eisenhower matrix) leveraging the existing scoring data.
- Allow users to customize weights dynamically instead of fixed presets.
- Incorporate calendar intelligence (weekends/holidays) into urgency.
- Capture feedback on suggestions to tune weights over time.

