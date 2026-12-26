# Mangathèque

Application personnelle pour gérer une collection de mangas papier : page statique hébergée par GitHub Pages, base PostgreSQL et authentification Supabase, alertes quotidiennes par GitHub Actions et Discord. Aucun serveur applicatif ni étape de compilation n'est nécessaire.

> [WARNING] **Avant de commencer :** 
> L'offre gratuite de Supabase peut mettre en pause les projets peu actifs et impose des quotas. « Sans serveur à maintenir » ne signifie pas disponibilité garantie ni sauvegardes gratuites. Consultez les limites actuelles de Supabase et gardez une copie de vos données.

## 1. Créer le projet Supabase

1. Créez un projet dans le [tableau de bord Supabase](https://supabase.com/dashboard). 
   - Choisissez une région proche de vous.
   - Conservez le mot de passe de la base dans un gestionnaire de mots de passe : **il n'est pas utilisé par cette application**.
2. Attendez la fin de la création du projet.
3. Dans **Project Settings → API Keys** (ou le bouton **Connect**, selon la version du tableau de bord), copiez :
   - l'URL du projet, de la forme `https://<project-ref>.supabase.co` ;
   - la clé **Publishable**, de la forme `sb_publishable_...`. 
     > Une ancienne clé `anon` est également une clé publique utilisable par le navigateur.
4. **Ne copiez jamais** une clé **Secret** (`sb_secret_...`) ou l'ancienne clé `service_role` dans `index.html`, dans GitHub Pages ou dans un message public. Ces clés privilégiées contournent les politiques RLS. 
>[!IMPORTANT]
> Voir la documentation Supabase sur les [types de clés API](https://supabase.com/docs/guides/getting-started/api-keys).

### Créer les tables et les vues

1. Ouvrez **SQL Editor → New query**.
2. Ouvrez [`schema.sql`](./schema.sql), copiez son contenu complet dans l'éditeur SQL et exécutez la requête.
3. Attendez le résultat de réussite. Le script crée les trois tables, les contraintes, le trigger, les vues et les politiques RLS. Il est réexécutable pour ces objets.
4. Dans **Table Editor**, vérifiez que `series`, `volumes` et `release_alerts_sent` existent. 
- Dans **Database → Policies**, vérifiez que RLS est activé pour chacune et que la politique d'accès est destinée au rôle `authenticated`.

**Ne désactivez pas RLS.** N'ajoutez pas de politique `anon` et ne rendez pas les tables publiques. Les vues sont configurées avec `security_invoker = true` pour respecter les autorisations du demandeur. L'application utilise les vues `shopping_list_compact` et les tables sous une session authentifiée.

### Réglages API et base de données

- **API / Data API :** laissez l'accès Data API et le schéma `public` exposé selon les réglages standards du projet ; l'application utilise l'API REST Supabase (`supabase-js`). 
   - La sécurité des opérations de collection repose sur RLS et les privilèges SQL créés par le script, pas sur le secret de base de données.
- **Extensions PostgreSQL :** aucune activation manuelle n'est requise pour ce schéma sur PostgreSQL 15+.
- **Mot de passe PostgreSQL, pooler, connexions réseau, fonctions Edge et Storage :** ne changez rien pour cette application ; ils ne sont pas utilisés.
- Après l'exécution de `schema.sql`, ne supprimez pas les politiques ni les `GRANT` associés pour « réparer » un accès. En cas d'erreur d'autorisation, vérifiez d'abord que l'utilisateur est connecté, que le SQL a été exécuté en entier, et que les tables ont bien RLS activé.

## 2. Régler Supabase Auth pour un compte personnel

L'écran de l'application offre **uniquement la connexion par e-mail et mot de passe** (`signInWithPassword`) : il ne propose ni inscription, ni réinitialisation de mot de passe.

1. Dans **Authentication → Sign In / Providers** :
   - dans la section **User Signups**, désactivez **Allow new users to sign up** après la création de votre compte. Cela bloque les inscriptions Auth, mais ne bloque pas la connexion des utilisateurs existants ;
   - ouvrez le fournisseur **Email** et laissez **Email provider** activé ;
   - dans les options de ce fournisseur, laissez **Confirm email** activé (recommandé). Le compte créé dans le tableau de bord doit être confirmé avant la connexion si son statut le demande.
2. Créez votre utilisateur depuis **Authentication → Users → Add user → Create new user**. Saisissez votre propre e-mail et un mot de passe fort. Si le formulaire propose **Auto Confirm User** ou **Confirm email**, activez cette option pour votre compte personnel afin de pouvoir vous connecter tout de suite.
3. Dans **Authentication → URL Configuration** :
   - réglez **Site URL** sur l'URL HTTPS exacte de votre site, avec le chemin du dépôt si c'est un site de projet. Pour le dépôt réel `Mangatheques`, utilisez `https://Nathanfurrylax.github.io/Mangatheques/` ;
   - ajoutez cette même URL exacte à **Redirect URLs**. N'ajoutez pas `*` ou un joker large en production.
   
   La connexion par mot de passe actuelle ne redirige pas vers un fournisseur tiers. Ces URL restent néanmoins importantes comme destination par défaut d'Auth et si vous activez plus tard les liens de confirmation ou de récupération de compte. Consultez la documentation Supabase sur la [configuration des URL de redirection](https://supabase.com/docs/guides/auth/redirect-urls).
4. **Anonymous sign-ins : désactivé**. **Manual account linking : laissez désactivé**. Les options de durée de session, d'expiration/rotation des refresh tokens et de protection anti-abus peuvent rester à leur valeur par défaut ; l'application utilise la persistance et le renouvellement de session gérés par `supabase-js`.
5. Si vous ne configurez pas de SMTP personnalisé, laissez le service e-mail fourni par Supabase tel quel. Ses limites d'envoi ne conviennent pas nécessairement à un service public à grande échelle ; ce projet n'a pas de formulaire d'inscription ou de récupération par e-mail.

### Important : les données ne sont pas isolées par utilisateur

Les politiques présentes dans `schema.sql` autorisent **tout utilisateur authentifié** à consulter et modifier **toutes les lignes** des trois tables. Le schéma ne contient pas de colonne `user_id`. C'est adapté à un compte personnel avec inscriptions publiques désactivées, mais **ce n'est pas une architecture multi-utilisateur privée**.

Ne réactivez pas **Allow new users to sign up** pour partager le site avec des comptes séparés : chaque compte pourrait lire, modifier et supprimer la même collection. Pour une vraie séparation par utilisateur, il faut d'abord modifier le schéma (propriétaire sur les lignes et politiques RLS utilisant `auth.uid()`), puis tester ces politiques avant d'autoriser d'autres comptes.

## 3. Publier sur GitHub Pages

1. Poussez les fichiers du projet dans un dépôt GitHub. Vérifiez que `index.html`, `manifest.json`, `icon.svg` et `sw.js` sont à la racine publiée.
   
   GitHub Pages publie un site accessible publiquement, même si le dépôt source est privé lorsque le forfait l'autorise. Ne mettez donc jamais de secrets, de clés privées ou de données personnelles dans les fichiers publiés. Le code de cette application contient uniquement la clé Supabase publique.
2. Dans le dépôt, ouvrez **Settings → Pages → Build and deployment**.
3. Pour **Source**, sélectionnez **Deploy from a branch**.
4. Choisissez la branche contenant les fichiers (souvent `main`) et le dossier `/(root)`, puis cliquez sur **Save**.
5. Attendez la publication et ouvrez l'URL affichée dans Pages en HTTPS. Ici, le dépôt réel est [`Nathanfurrylax/Mangatheques`](https://github.com/Nathanfurrylax/Mangatheques) ; son URL GitHub Pages sera donc `https://Nathanfurrylax.github.io/Mangatheques/`. Les noms de dépôt sont sensibles à la casse dans les URL : utilisez exactement `Mangatheques`, avec un `s` final. Un dépôt `<compte>.github.io` est publié à la racine `https://<compte>.github.io/`.
6. Dans l'écran de connexion de Mangathèque, renseignez l'URL du projet Supabase et la clé **Publishable** (ou legacy `anon`). Cliquez **Enregistrer et connecter**, puis connectez-vous avec l'utilisateur créé à l'étape Auth.

La configuration Supabase est stockée dans le `localStorage` de ce navigateur. Il faut la saisir à nouveau sur chaque appareil ou navigateur. Seule la clé publique peut y être stockée ; elle ne protège pas les données à elle seule, ce sont la session et RLS qui contrôlent les accès.

### Essai rapide

- **Scanner :** testez la saisie manuelle avec un ISBN valide. La caméra nécessite l'autorisation du navigateur et une origine HTTPS ; elle lit les codes EAN-13. Le navigateur interroge Google Books puis Open Library en fallback pour préremplir les champs ; vous pouvez toujours corriger les métadonnées avant l'ajout.
- **Manquants :** la vue utilise `total_volumes_vf` et le numéro `owned` le plus élevé pour établir la plage à vérifier. Tout tome déjà enregistré dans cette plage (y compris `wishlist` ou `ordered`) est considéré comme présent et n'apparaît pas dans la liste. Le trigger augmente `total_volumes_vf` lors de l'insertion ou de la mise à jour d'un tome, quel que soit son statut ; il ne le diminue pas lors d'une suppression.
- **Prêts :** prêtez un tome déjà possédé depuis son résultat de scan ; son retour peut ensuite être enregistré dans l'onglet **Prêts**.
- Les données de collection nécessitent une connexion réseau. Le service worker met en cache quelques fichiers de la coque PWA, pas une copie hors ligne de la base.

## 4. Configurer les alertes Discord (facultatif)

Les alertes sont indépendantes de l'application web. Pour les activer :

1. Dans Discord, créez un webhook dans les réglages du salon où vous voulez recevoir les alertes et copiez son URL. Traitez cette URL comme un secret.
2. Dans le dépôt GitHub, ouvrez **Settings → Secrets and variables → Actions**.
3. Dans **Repository secrets**, créez exactement :
   - `SUPABASE_URL` : URL du projet, la même que celle saisie dans l'application ;
   - `SUPABASE_SERVICE_KEY` : clé **Secret** `sb_secret_...` ou ancienne clé `service_role` ;
   - `DISCORD_WEBHOOK_URL` : URL privée du webhook Discord.
4. Laissez `MANGA_NEWS_RSS_URL` vide pour utiliser le flux par défaut `https://www.manga-news.com/index.php/feed/news`. Pour le remplacer, ajoutez-le dans **Repository variables** (pas dans les secrets), avec une URL HTTPS complète.
5. Vérifiez que **Actions** est autorisé pour le dépôt (**Settings → Actions → General**) et que le fichier `.github/workflows/releases.yml` est présent sur la branche par défaut. Le workflow est planifié avec `0 8 * * *` (08:00 UTC), et peut être lancé manuellement depuis **Actions → Manga release alerts → Run workflow**.

La clé secrète Supabase est nécessaire au script serveur d'alertes parce qu'il utilise les tables `series` et `release_alerts_sent` en dehors d'une session utilisateur. Elle ne sert jamais à l'application web. Le script compare le titre des actualités RSS aux séries marquées `ongoing` et mémorise les URL déjà alertées. La correspondance reste heuristique : une actualité contenant le nom de la série et un marqueur de sortie peut produire une alerte non pertinente. Le planning GitHub Actions peut démarrer avec retard ; 08:00 UTC correspond à 09:00 en heure d'hiver française et 10:00 en heure d'été.

## 5. Importer une liste d'ISBN (facultatif)

Le script `scripts/bulk_import.py` s'exécute localement. Créez `isbns.txt` à la racine du dépôt avec un ISBN par ligne (ISBN-10 ou ISBN-13). Les lignes vides et les commentaires commençant par `#` sont ignorés.

Dans PowerShell, à la racine du projet :

```powershell
python -m pip install -r requirements.txt
$env:SUPABASE_URL = "https://<project-ref>.supabase.co"
$env:SUPABASE_SERVICE_KEY = "<cle-secrete-sb_secret-ou-service_role>"
python scripts/bulk_import.py
```

Le script vérifie le chiffre de contrôle, convertit les ISBN-10 au format ISBN-13, consulte Google Books puis Open Library en fallback, et ignore les ISBN ou tomes déjà présents. Si aucun numéro de tome ne peut être reconnu dans les métadonnées, il signale l'échec au lieu de choisir un numéro arbitraire. Le script utilise la clé privilégiée : ne publiez ni `isbns.txt` s'il contient des données privées, ni vos variables d'environnement, ni la clé.

Pour choisir un autre fichier : `python scripts/bulk_import.py --file "C:\chemin\isbns.txt"`.

## 6. Installer sur mobile

1. Ouvrez l'URL HTTPS publiée sur GitHub Pages dans Safari (iOS) ou Chrome (Android).
2. iOS : **Partager → Sur l'écran d'accueil**. Android : menu du navigateur → **Installer l'application** ou **Ajouter à l'écran d'accueil**.
3. Autorisez l'accès caméra lorsque le navigateur le demande. Si la caméra échoue, vérifiez l'autorisation du site et que l'adresse est en HTTPS.

Le manifeste et l'icône SVG fournissent les métadonnées d'installation. Le mode hors ligne ne permet pas de scanner ni d'accéder à Supabase sans réseau.

## Fichiers principaux

- [`schema.sql`](./schema.sql) : tables, contraintes, trigger, vues et RLS.
- [`index.html`](./index.html) : interface responsive sans framework de build.
- [`manifest.json`](./manifest.json), [`icon.svg`](./icon.svg), [`sw.js`](./sw.js) : éléments PWA.
- [`scripts/bulk_import.py`](./scripts/bulk_import.py) : import local d'ISBN.
- [`scripts/check_releases.py`](./scripts/check_releases.py) : alertes RSS vers Discord.
- [`.github/workflows/releases.yml`](./.github/workflows/releases.yml) : exécution quotidienne des alertes.
- [`CHANGELOG.md`](./CHANGELOG.md) : historique des évolutions et corrections.
