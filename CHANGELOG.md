# Changelog

Toutes les modifications notables de Mangathèque sont documentées dans ce fichier.

Le format est inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et respecte les versions publiées de manière chronologique.

## [Non publié]

### Ajouté

- Refonte complète de l'interface avec une direction sombre, des ambiances lumineuses orange/bleu, des animations discrètes et une navigation tactile fixe sur mobile.
- Nouvelle vue d'ensemble avec statistiques synchronisées : tomes possédés, lectures terminées, dépenses et valeur neuve.
- Cartes modernisées pour les tomes manquants, les prêts et les résultats du scanner.
- Fallback vers Open Library dans le scanner web lorsque Google Books ne répond pas, retourne un statut HTTP d'erreur ou ne connaît pas l'ISBN.
- Affichage explicite de la source ayant fourni les métadonnées du tome.
- Log indiquant l'utilisation d'Open Library dans l'import Python en masse.

### Corrigé

- Correction du nom GitHub Pages dans la documentation : le dépôt est `Nathanfurrylax/Mangatheques`, avec un `s` final.
- L'ISBN `9782373499759` (Bloom, tome 1, Nobi Nobi, 2025) peut maintenant être reconnu via Open Library lorsque Google Books ne retourne aucun résultat.
- Validation améliorée du titre et du numéro de tome à partir des formats `Bloom, Tome 1`, `Tome 1`, `Vol. 1` et `Volume 1`.

### Sécurité

- Le fallback conserve uniquement des appels API HTTPS publics.
- Aucun secret, clé Supabase privilégiée ou webhook n'est ajouté au navigateur ou au manifeste PWA.

## 2026-12-26

### Ajouté

- Application PWA mobile-first avec Tailwind CDN, Supabase Auth, scanner HTML5 EAN-13 et saisie manuelle d'ISBN.
- Onglets Scanner, Manquants et Prêts.
- Actions rapides pour marquer un tome lu, enregistrer un prêt ou confirmer son retour.
- Schéma PostgreSQL Supabase avec tables `series`, `volumes` et `release_alerts_sent`, vues agrégées, trigger de synchronisation et RLS.
- Import massif Python depuis `isbns.txt` avec Google Books et Open Library.
- Contrôle quotidien Manga-News vers Discord avec GitHub Actions.
