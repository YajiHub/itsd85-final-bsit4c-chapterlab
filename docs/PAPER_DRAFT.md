# ChapterLab: An AI Assisted Workspace for Chapter Review and Exam Practice

**Author:** [Student name], College of Information Sciences and Computing, [University]

## Abstract

ChapterLab is a web application for transforming lesson excerpts into interactive chapter reviews. It combines structured generation, source passage validation, saved quiz attempts and practice of missed questions. The application uses a React client, FastAPI REST service and PostgreSQL. Local testing established the operation of the implemented workflows using a predetermined model response. The planned evaluation will examine generated question correctness, citation support, generation time and user acceptance. Final conclusions are pending this evaluation.

## I. Introduction

College students preparing for examinations often use multiple lesson notes and practice resources. ChapterLab combines a concept guide with scenario practice and directly inspectable source passages. The study examines whether this workflow is usable and whether the generated questions remain supported by the submitted text.

## II. Related work

Gemini Canvas and Quizlet provide interactive study material generation. ChapterLab implements a dedicated workspace for reviewing one source excerpt and retaining practice history. Relevant literature on active recall, retrieval practice, source validation and AI assisted learning should be reviewed and cited during final paper preparation.

## III. Methodology

The system was developed as a separate React client and REST API backed by PostgreSQL. The API validates generated study packs against structural rules and the source paragraphs. Attempts store question snapshots, and the backend calculates quiz scores and creates retries using missed items. Automated tests cover API and browser behavior. The proposed quality evaluation uses four original excerpts and five questions per excerpt; the user evaluation involves at least five consenting college students completing the core workflow and answering the course questionnaires.

## IV. Results and discussion

Local testing completed 178 backend tests with 95.26% line coverage and four browser tests across desktop and mobile. The frontend compiled successfully. The browser tests used the stub provider, which confirms application behavior but does not measure model quality. Insert the real provider results, participant outcomes, figures and interpretation after collecting data. Record failures and sample sizes.

## V. Conclusion

The study workflow has been implemented and tested locally. The final evaluation will establish the observed quality and usability of the pilot. Deployment status, limitations and future work will be reported using the verified release evidence.

## References to verify and expand

Google, Gemini Apps Help, "Create docs, apps and more with Canvas." https://support.google.com/gemini/answer/16047321

Quizlet, "AI study tools." https://quizlet.com/features/ai-study-tools

Google, Gemini API, "Structured outputs." https://ai.google.dev/gemini-api/docs/structured-output

Complete the required IEEE citation list and format once the related work and evaluation have been finalized.
