Cybersecurity Capstone Weekly Team Checklist

Use this checklist each week to make sure your team is making consistent progress.

Team: Good Friends | Project: Kestrel | Week of October 5, 2026

1. This Week's Goal

[X] We identified the main goal for this week.

[ ] Everyone on the team understands what should be completed by the end of the week.

[X] This week's work directly supports our final project.

This week's goal:

Complete the initial domain-classifier experiments and review the database and analytics implementation. Use the results to plan software refinement before moving onto hardware implementation.

2. Team Responsibilities

[ ] Each team member has a clear task.

[ ] Tasks are divided reasonably among team members.

[ ] Everyone contributed meaningful work this week.

[ ] We know who is responsible for unfinished tasks.

| Team Member | Main Task This Week | Status |
| --- | --- | --- |
| Owen Chilson | Proposed: ML refinement and software integration. | ☐ Not Started ☐ In Progress ☐ Complete |
| Lacen VanDenBerg | Proposed: database and analytics refinement. | ☐ Not Started ☐ In Progress ☐ Complete |
| Suzuko Theede | Proposed: dashboard integration and refinement. | ☐ Not Started ☐ In Progress ☐ Complete |

Proposed next-step responsibilities; confirm assignments and individual completion status with the team.

3. Project Development

Check the items that apply to your project this week.

[ ] Research

[X] System/design planning

[ ] UI or dashboard design

[X] Coding/development

[X] Dataset preparation

[X] AI/ML development

[ ] Network/security configuration

[X] Testing - ML experiments only; full software testing remains.

[ ] Debugging

[X] Documentation

[ ] User evaluation

Other: __________________________

4. Evidence of Progress

[X] By the end of the week, our team has something concrete to show.

This could include:

[X] New code

[ ] Working feature

[ ] Screenshot

[ ] Mockup/wireframe

[ ] Diagram

[X] Dataset

[ ] Test result

[X] Experiment result

[ ] Research findings

[X] Updated documentation

[ ] GitHub commits

Other: __________________________

What can we show this week?

Domain dataset and preparation scripts; SQLite schema, importer, and analytics queries; shared data contracts; and an executed ML notebook with three model comparisons and saved model weights.

Evidence: notebooks/domain_classifier_experiments.ipynb, src/kestrel/storage/, src/kestrel/analytics/queries.py, and models/experiments/20261006T035917820418Z/.

5. Testing and Validation

[ ] We tested what we developed this week. - ML experiments only; full software testing remains.

[X] We recorded whether it worked as expected.

[X] We identified bugs, limitations, or unexpected behavior.

[X] We did not assume something works without testing it.

What did we test?

Three hostname-based ML configurations were trained and evaluated on a separate validation split: character-average, character CNN, and class-weighted CNN.

What happened?

The character CNN performed best: 33.3% validation accuracy and 0.258 macro-F1. With the selected threshold, it reached 88.0% accuracy on the 14.6% of validation domains it accepted; the rest remained unknown. Final test-set evaluation and full application testing remain unfinished.

6. Problems and Challenges

[X] We identified any technical problems.

[ ] We identified any scope or time-management problems.

[ ] We discussed possible solutions as a team.

[ ] We know which problems require instructor feedback.

Biggest challenge this week:

The software components still need integration and refinement. Classification is weak for several categories, and the current Flask routes have indentation errors that prevent startup.

Our current plan to address it:

Fix application and database/API issues, connect known-domain lookup and ML fallback to stored results, improve weak classification categories, and connect the dashboard to real data. Verify the complete local workflow before hardware deployment.

7. Scope Check

Ask yourselves:

Are we still building what we originally proposed? Yes; the focus remains DNS classification and understandable usage analytics.

Is our project becoming too large? Keep the scope controlled by completing software integration before hardware work.

Are we adding features that are not necessary for the MVP? No additional features are planned for this work period.

Do we need to simplify anything? Prioritize the core data flow and dashboard before optional features.

Are our core features still realistic for this semester? Reassess after the integrated local demonstration; hardware readiness is not yet established.

Minimum Viable Product Check

If the semester ended soon, what is the minimum version of our project that must work?

Collect DNS events, classify known domains with an ML fallback for unknown domains, save results in SQLite, and display useful usage summaries in the dashboard. Preserve unknown results when the model cannot make a reliable prediction.

8. Research Question Check

[X] Our development still connects to our research question.

[X] We are collecting evidence that will eventually help us answer the research question.

[X] We are thinking about how we will evaluate whether the project is successful.

What evidence are we collecting?

Validation accuracy, per-category performance, accepted-prediction accuracy and coverage, and saved model outputs. Next, collect end-to-end software results and dashboard feedback; hardware and live-network measurements will follow software refinement.

9. GitHub / Documentation Check

If applicable:

[ ] Code has been committed to the project repository.

[ ] Commit messages clearly describe the changes.

[X] Important design decisions have been documented.

[X] Setup instructions are being updated.

[ ] Team members are not keeping important project files only on personal computers.

Commit/push status and teammate access still need confirmation. Keep setup and integration instructions current and preserve an evaluation summary alongside the project documentation.

10. End-of-Week Reflection

What did we accomplish this week?

Prepared the domain dataset, implemented database and analytics components, set up the notebook environment, and completed the first comparison of three ML models with exported results. Existing dashboard prototypes and data contracts provide the foundation for integration.

What did not get completed?

Full software integration, classifier refinement, final evaluation, and hardware implementation.

Why?

The separate components need debugging and integration, and the first ML results show accuracy and coverage limitations that should be addressed before hardware deployment.

What is the priority for next week?

Refine the software first: fix the Flask routes and database/API behavior, integrate lookup and ML classification with storage, improve classifier performance, and connect the dashboard to live API data. Demonstrate the complete software workflow locally before moving onto the hardware implementation.

Before You Finish

Your team should be able to answer these five questions every week:

What did we plan to accomplish? Develop the software components and run the initial classifier experiments.

What did we actually accomplish? Prepared the dataset, added database/analytics code, and exported the first ML comparison.

What evidence can we show? Source code, the dataset, validation metrics, and saved model weights.

What problem is currently slowing us down? Integration defects and limited classifier accuracy and accepted coverage.

What are we doing next? Refine and verify the software before moving onto hardware implementation.

A good capstone project should show visible progress every week, even when that progress involves discovering that an approach does not work and adjusting the plan.
