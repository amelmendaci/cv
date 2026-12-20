# Générateur d'examens blancs CCAR-F

Génère un examen blanc **Claude Certified Architect – Foundations** calqué sur le guide officiel (v1.2) :

| Exigence réelle | Reproduit |
|---|---|
| 60 questions, 120 min, QCM à réponse unique (4 options) | oui (chrono dans l'interface) |
| 4 scénarios tirés au hasard parmi 6 | oui (`--scenarios` pour forcer) |
| Poids : 27 / 18 / 20 / 20 / 15 % → 16 / 11 / 12 / 12 / 9 questions | oui, exact, et toutes les task statements sont balayées |
| Questions rattachées au scénario et à une task statement | oui |
| Score 100–1000, passage à 720, % par domaine | oui (le scaling réel n'est pas publié : le score est une estimation linéaire) |

## Fonctionnement (l'agent)
1. **Plan** : tire les scénarios, répartit les questions par domaine et task statement en respectant les domaines primaires de chaque scénario et en équilibrant (~15 par scénario).
2. **Génération** : un appel par lot de 8 questions, avec le guide complet en contexte (mis en cache) et sortie structurée validée par schéma. Les options sont mélangées par le code, pas par le modèle (pas de biais de position).
3. **Vérification en aveugle** : une seconde instance répond sans voir la solution ; toute question où elle diverge ou juge l'item ambigu est régénérée une fois, puis marquée « douteuse » si elle l'est encore.
4. **Anti-répétition** : les énoncés des examens précédents (`exams/`) sont passés au générateur.
5. **Sortie** : `exams/exam-AAAAMMJJ-HHMMSS.html` (autonome, à ouvrir dans le navigateur) et le `.json` correspondant.

## Utilisation
```bash
cd ccar-mock-exam
pip install -r requirements.txt
ant auth login            # ou : export ANTHROPIC_API_KEY=...
```
Téléchargez le guide d'examen officiel (PDF v1.2) depuis la page de la certification et placez-le dans `guide/` :
https://anthropic-partners.skilljar.com/claude-certified-architect-foundations-certification

```bash
python generate_exam.py --guide guide/Claude-Certified-Architect-Foundations-Exam-Guide-v1.2.pdf
```
Options : `--questions 20` (mini-examen), `--scenarios 1 3 5 6`, `--seed 42`, `--no-verify` (moins cher), `--model claude-opus-5-5`.

Coût indicatif : quelques dollars par examen de 60 questions (estimation, non mesurée). Le guide n'est pas versionné (`.gitignore`) : il appartient à Anthropic.

## Limites à connaître
- Les questions sont générées par un modèle : la vérification en aveugle réduit les erreurs mais ne les supprime pas. Si une explication vous semble fausse, confrontez-la au guide ou à la documentation officielle avant de l'apprendre.
- Aucun examen blanc ne remplace les exercices pratiques du guide (§8) : construisez réellement l'agent, le serveur MCP et la config Claude Code.
