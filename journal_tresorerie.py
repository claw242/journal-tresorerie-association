"""Journal de tresorerie d'association a partir d'un export CSV de banque.

Loupe & Lettres, cree avec l'aide de l'IA. Licence MIT.
Exemple : python3 journal_tresorerie.py exemple-releve.csv --sortie journal.csv
"""
import csv
import io
import re
import sys
import argparse
import unicodedata
from datetime import date

INCONNUE = "A classer"

LIBELLES_DATE = ("date", "date operation", "date de l'operation", "date comptable",
                 "dateop", "date valeur")
LIBELLES_TEXTE = ("libelle", "libelle de l'operation", "description", "label",
                  "operation", "intitule", "detail", "motif", "counterparty",
                  "contrepartie")
LIBELLES_DEBIT = ("debit", "debits", "sortie", "sorties", "depense")
LIBELLES_CREDIT = ("credit", "credits", "entree", "entrees", "recette")
LIBELLES_MONTANT = ("montant", "amount", "montant de l'operation", "somme")
LIBELLES_SOLDE = ("solde", "balance", "accountbalance", "solde apres")


class ErreurReleve(Exception):
    """Probleme de lecture du releve, avec un message pour le tresorier."""


def sans_accent(texte):
    """Minuscules, sans accents, espaces normalises (pour comparer)."""
    texte = unicodedata.normalize("NFKD", texte or "")
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    texte = texte.replace("\u2019", "'").replace("\ufeff", "")
    return re.sub(r"\s+", " ", texte).strip().lower()


def decoder(octets):
    """UTF-8 (avec ou sans BOM) d'abord, puis Windows-1252, puis Latin-1."""
    for encodage in ("utf-8-sig", "cp1252"):
        try:
            return octets.decode(encodage)
        except UnicodeDecodeError:
            pass
    return octets.decode("latin-1")


def detecter_separateur(texte):
    """Choisit entre ';' ',' tabulation et '|' celui qui donne des lignes regulieres."""
    lignes = [l for l in texte.splitlines() if l.strip()][:30]
    meilleur, meilleur_score = ";", -1
    for sep in (";", "\t", "|", ","):
        try:
            lignes_lues = list(csv.reader(lignes, delimiter=sep))
        except csv.Error:
            continue
        largeurs = [len(l) for l in lignes_lues]
        if not largeurs or max(largeurs) < 2:
            continue
        # la largeur la plus frequente, et combien de lignes l'ont
        frequente = max(set(largeurs), key=largeurs.count)
        score = largeurs.count(frequente) * 100 + frequente
        if score > meilleur_score:
            meilleur, meilleur_score = sep, score
    return meilleur


def lire_date(texte):
    """JJ/MM/AAAA, JJ-MM-AAAA, JJ.MM.AAAA, JJ/MM/AA ou AAAA-MM-JJ. Sinon None."""
    t = (texte or "").strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?", t)
    if m:
        a, mo, j = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2}|\d{4})(?:[ T].*)?", t)
        if not m:
            return None
        j, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a < 100:
            a += 2000
    try:
        return date(a, mo, j)
    except ValueError:
        return None


def lire_montant(texte):
    """Montant en centimes (entier). Vide -> None. Gere '1 234,56', '1.234,56',
    '1,234.56', '-12,50', '12,50 EUR', '(12.50)'. Leve ErreurReleve sinon."""
    t = (texte or "").strip().replace("\u00a0", " ").replace("\u202f", " ")
    if t == "":
        return None
    negatif = False
    if t.startswith("(") and t.endswith(")"):
        negatif, t = True, t[1:-1].strip()
    t = re.sub(r"(?i)\s*(eur|euros?|\u20ac)\s*$", "", t).strip()
    if t.startswith("-"):
        negatif, t = True, t[1:]
    elif t.startswith("+"):
        t = t[1:]
    elif t.endswith("-"):
        negatif, t = True, t[:-1]
    t = t.replace(" ", "")
    if not re.fullmatch(r"[\d.,]+", t) or not re.search(r"\d", t):
        raise ErreurReleve("montant illisible : %r" % texte)
    decimal = None
    derniere_virg, dernier_pt = t.rfind(","), t.rfind(".")
    if derniere_virg >= 0 and dernier_pt >= 0:
        # deux sortes de separateurs : le dernier est le separateur decimal
        decimal = "," if derniere_virg > dernier_pt else "."
    elif derniere_virg >= 0 or dernier_pt >= 0:
        sep = "," if derniere_virg >= 0 else "."
        parties = t.split(sep)
        # un euro a 2 decimales : un seul separateur suivi de 3 chiffres = milliers
        if len(parties) == 2 and len(parties[1]) != 3:
            decimal = sep
    if decimal:
        entier, _, frac = t.rpartition(decimal)
        entier = re.sub(r"[.,]", "", entier)
    else:
        entier, frac = re.sub(r"[.,]", "", t), ""
    if len(frac) > 2:
        raise ErreurReleve("montant avec plus de 2 decimales : %r" % texte)
    cents = int(entier or "0") * 100 + int((frac + "00")[:2])
    return -cents if negatif else cents


def formater(cents):
    """Centimes -> '1 234,56' (virgule decimale, espace pour les milliers)."""
    signe = "-" if cents < 0 else ""
    cents = abs(cents)
    entier = "{:,}".format(cents // 100).replace(",", " ")
    return "%s%s,%02d" % (signe, entier, cents % 100)


def trouver_entete(lignes):
    """Cherche la ligne d'en-tete (certaines banques ajoutent des lignes avant)."""
    for i, ligne in enumerate(lignes[:40]):
        noms = [sans_accent(c) for c in ligne]
        a_date = any(n in LIBELLES_DATE for n in noms)
        a_montant = any(n in LIBELLES_MONTANT + LIBELLES_DEBIT + LIBELLES_CREDIT
                        for n in noms)
        if a_date and a_montant:
            return i, noms
    raise ErreurReleve(
        "Aucune ligne d'en-tete reconnue. Il faut au moins une colonne de date "
        "et une colonne de montant (ou debit / credit).")


def indice(noms, liste):
    for i, n in enumerate(noms):
        if n in liste:
            return i
    return None


def lire_releve(octets):
    """Retourne la liste des operations (date, libelle, montant en centimes,
    solde en centimes ou None), triees de la plus ancienne a la plus recente."""
    texte = decoder(octets)
    sep = detecter_separateur(texte)
    lignes = [l for l in csv.reader(io.StringIO(texte), delimiter=sep)
              if any(c.strip() for c in l)]
    debut, noms = trouver_entete(lignes)
    i_date = indice(noms, LIBELLES_DATE)
    i_texte = indice(noms, LIBELLES_TEXTE)
    i_debit = indice(noms, LIBELLES_DEBIT)
    i_credit = indice(noms, LIBELLES_CREDIT)
    i_montant = indice(noms, LIBELLES_MONTANT)
    i_solde = indice(noms, LIBELLES_SOLDE)
    if i_montant is None and i_debit is None and i_credit is None:
        raise ErreurReleve("Aucune colonne de montant reconnue.")

    def case(ligne, i):
        return ligne[i] if i is not None and i < len(ligne) else ""

    operations = []
    for numero, ligne in enumerate(lignes[debut + 1:], start=debut + 2):
        d = lire_date(case(ligne, i_date))
        if d is None:
            continue  # ligne de total, de pied de page ou vide
        try:
            if i_montant is not None and case(ligne, i_montant).strip():
                montant = lire_montant(case(ligne, i_montant))
            else:
                cr = lire_montant(case(ligne, i_credit))
                de = lire_montant(case(ligne, i_debit))
                # un debit saisi en positif est une sortie
                montant = (cr or 0) - abs(de or 0)
            solde = lire_montant(case(ligne, i_solde)) if i_solde is not None else None
        except ErreurReleve as e:
            raise ErreurReleve("ligne %d : %s" % (numero, e))
        operations.append({"date": d, "libelle": case(ligne, i_texte).strip(),
                           "montant": montant, "solde": solde})
    if not operations:
        raise ErreurReleve("Aucune operation lue : verifiez le fichier.")
    # fichier du plus recent au plus ancien : on le retourne avant de trier
    if operations[0]["date"] > operations[-1]["date"]:
        operations.reverse()
    operations.sort(key=lambda o: o["date"])  # tri stable
    return operations


def lire_categories(octets):
    """Regles 'mot_cle;categorie' -> liste ordonnee (mot sans accent, categorie)."""
    texte = decoder(octets)
    sep = detecter_separateur(texte)
    regles = []
    for ligne in csv.reader(io.StringIO(texte), delimiter=sep):
        if len(ligne) < 2 or not ligne[0].strip() or ligne[0].lstrip().startswith("#"):
            continue
        mot = sans_accent(ligne[0])
        if mot in ("mot_cle", "mot cle", "mot-cle"):
            continue
        regles.append((mot, ligne[1].strip()))
    return regles


def categoriser(operations, regles):
    """Ajoute la cle 'categorie' ; la premiere regle qui correspond gagne."""
    for o in operations:
        lib = sans_accent(o["libelle"])
        o["categorie"] = next((cat for mot, cat in regles if mot in lib), INCONNUE)
    return operations


def controle(operations, solde_debut=None, solde_fin=None):
    """Retourne (lignes de texte, ok). ok vaut None si rien ne peut etre controle."""
    recettes = sum(o["montant"] for o in operations if o["montant"] > 0)
    depenses = -sum(o["montant"] for o in operations if o["montant"] < 0)
    sortie = []
    ok = None
    avec_solde = [o for o in operations if o["solde"] is not None]
    # coherence ligne a ligne quand la banque donne le solde apres chaque operation
    if len(avec_solde) == len(operations) and len(operations) > 1:
        ecarts = [b["date"].isoformat() + " " + b["libelle"]
                  for a, b in zip(operations, operations[1:])
                  if a["solde"] + b["montant"] != b["solde"]]
        if ecarts:
            ok = False
            sortie.append("ATTENTION : la colonne solde ne suit pas les montants sur "
                          "%d ligne(s), par exemple : %s" % (len(ecarts), ecarts[0]))
        else:
            sortie.append("La colonne solde de la banque suit bien les montants, ligne par ligne.")
    if solde_debut is None and avec_solde and operations[0]["solde"] is not None:
        solde_debut = operations[0]["solde"] - operations[0]["montant"]
        sortie.append("Solde de debut deduit du releve : %s" % formater(solde_debut))
    if solde_fin is None and operations[-1]["solde"] is not None:
        solde_fin = operations[-1]["solde"]
        sortie.append("Solde de fin lu dans le releve : %s" % formater(solde_fin))
    if solde_debut is None or solde_fin is None:
        sortie.append("Controle du solde non fait : donnez --solde-debut et --solde-fin.")
        return sortie, ok
    calcule = solde_debut + recettes - depenses
    egal = calcule == solde_fin
    sortie.append("Controle : %s + %s - %s = %s ; solde de fin attendu %s -> %s" % (
        formater(solde_debut), formater(recettes), formater(depenses),
        formater(calcule), formater(solde_fin),
        "OK" if egal else "ECART de %s" % formater(solde_fin - calcule)))
    return sortie, (egal if ok is None else (ok and egal))


def synthese(operations):
    """Totaux par categorie et par mois : {nom: [recettes, depenses]} en centimes."""
    par_cat, par_mois = {}, {}
    for o in operations:
        k = 0 if o["montant"] > 0 else 1
        par_cat.setdefault(o["categorie"], [0, 0])[k] += abs(o["montant"])
        par_mois.setdefault(o["date"].strftime("%Y-%m"), [0, 0])[k] += abs(o["montant"])
    return par_cat, par_mois


def ecrire_journal(operations, chemin):
    """Journal CSV (UTF-8 avec BOM pour Excel, ';' et virgule decimale)."""
    with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Date", "Libelle", "Categorie", "Recette", "Depense"])
        for o in operations:
            m = o["montant"]
            w.writerow([o["date"].strftime("%d/%m/%Y"), o["libelle"], o["categorie"],
                        formater(m) if m > 0 else "", formater(-m) if m < 0 else ""])


def rapport(operations, solde_debut=None, solde_fin=None):
    """Texte du compte rendu ; retourne (texte, ok)."""
    par_cat, par_mois = synthese(operations)
    recettes = sum(v[0] for v in par_cat.values())
    depenses = sum(v[1] for v in par_cat.values())
    L = ["Journal de tresorerie : %d operations du %s au %s" % (
        len(operations), operations[0]["date"].strftime("%d/%m/%Y"),
        operations[-1]["date"].strftime("%d/%m/%Y")), "",
        "Par categorie (recettes / depenses) :"]
    for cat in sorted(par_cat):
        L.append("  %-28s %12s %12s" % (cat, formater(par_cat[cat][0]), formater(par_cat[cat][1])))
    L += ["", "Par mois (recettes / depenses / difference) :"]
    for mois in sorted(par_mois):
        r, d = par_mois[mois]
        L.append("  %s %12s %12s %12s" % (mois, formater(r), formater(d), formater(r - d)))
    L += ["", "Total recettes : %s" % formater(recettes),
          "Total depenses : %s" % formater(depenses), ""]
    lignes_controle, ok = controle(operations, solde_debut, solde_fin)
    L += lignes_controle
    inconnues = [o for o in operations if o["categorie"] == INCONNUE]
    if inconnues:
        L += ["", "%d operation(s) a classer : ajoutez une ligne mot_cle;categorie "
              "dans categories.csv. Exemples :" % len(inconnues)]
        L += ["  - %s" % o["libelle"] for o in inconnues[:5]]
    return "\n".join(L), ok


def principal(argv=None):
    p = argparse.ArgumentParser(description="Journal de tresorerie d'association "
                                "a partir d'un CSV de banque (Loupe & Lettres, cree avec l'aide de l'IA).")
    p.add_argument("releve", help="export CSV de la banque")
    p.add_argument("--categories", help="fichier mot_cle;categorie")
    p.add_argument("--solde-debut", help="solde avant la premiere operation, ex. 1500,00")
    p.add_argument("--solde-fin", help="solde apres la derniere operation, ex. 1763,20")
    p.add_argument("--sortie", help="ecrit le journal dans ce fichier CSV")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        with open(a.releve, "rb") as f:
            operations = lire_releve(f.read())
        regles = []
        if a.categories:
            with open(a.categories, "rb") as f:
                regles = lire_categories(f.read())
        debut = lire_montant(a.solde_debut) if a.solde_debut else None
        fin = lire_montant(a.solde_fin) if a.solde_fin else None
    except (ErreurReleve, OSError) as e:
        print("Erreur : %s" % e, file=sys.stderr)
        return 2
    categoriser(operations, regles)
    texte, ok = rapport(operations, debut, fin)
    print(texte)
    if a.sortie:
        ecrire_journal(operations, a.sortie)
        print("\nJournal ecrit dans %s" % a.sortie)
    return 1 if ok is False else 0


if __name__ == "__main__":
    sys.exit(principal())
