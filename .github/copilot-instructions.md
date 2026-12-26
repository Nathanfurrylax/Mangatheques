# Instructions Projet : Mangathèques (Local-First / Supabase / PWA)

## Architecture & Philosophie
- **Zéro serveur & Zéro build** : Le front-end doit rester un fichier `index.html` autonome (HTML5 + Vanilla JS + Tailwind CSS CDN + Supabase JS CDN). Ne jamais introduire Webpack, Vite, React ou `node_modules`.
- **Base de données** : PostgreSQL hébergé sur Supabase. Toute logique d'agrégation ou de calcul de tomes manquants doit être déportée dans des **vues SQL** ou **triggers PostgreSQL** plutôt que calculée côté client.
- **Sécurité** : Le Row Level Security (RLS) est activé sur toutes les tables. Le front-end utilise exclusivement `SUPABASE_ANON_KEY` avec session `authenticated`. Les scripts Python utilisent `SUPABASE_SERVICE_KEY` via variables d'environnement.

## Conventions Base de Données
- Tables : `series`, `volumes`, `release_alerts_sent`.
- Vues : `collection_summary`, `missing_volumes`, `shopping_list_compact` (toutes configurées avec `security_invoker = true`).
- Toute insertion de tome doit respecter `UNIQUE(series_id, volume_number)` et s'appuyer sur le trigger `trg_sync_max_volume` pour maintenir `series.total_volumes_vf`.

## Conventions Code
- **JavaScript** : Utiliser `async/await`, gérer proprement les erreurs Supabase (`{ data, error }`), optimiser l'interface pour mobile (boutons tactiles larges, caméra arrière `environment`, vibration au scan).
- **Python** : Typage explicite (Python 3.11+), gestion des timeouts HTTP (`timeout=10`), déduplication systématique avant envoi de notifications externes.
