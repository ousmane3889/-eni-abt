r"""
Teste le chatbot : recherche dans la base de connaissances et reponses.

Usage: python scripts/test_chatbot.py
       (L'app Flask doit etre lancee sur localhost:5000 pour les tests chat complets)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Charger .env
from dotenv import load_dotenv
load_dotenv()


def test_kb_search():
    """Test 1 : recherche dans la base de connaissances."""
    print("=" * 60)
    print("TEST 1 - Recherche dans la base de connaissances")
    print("=" * 60)

    from app import kb, build_system_prompt_from_kb

    queries = [
        "Quelle est l'organisation de l'ENI-ABT ?",
        "Décret et fonctionnement de l'ENI",
        "Formation continue",
        "Admission et inscription",
        "calendrier",
    ]

    for q in queries:
        prompt, results = build_system_prompt_from_kb(q)
        n = len(results)
        print(f"\nQuestion: {q}")
        print(f"  -> {n} extrait(s) trouve(s)")
        if results:
            r = results[0]
            text = (r.get("text") or "")[:200]
            src = (r.get("metadata") or {}).get("title") or (r.get("metadata") or {}).get("source") or "?"
            print(f"  Top source: {src[:60]}...")
            print(f"  Extrait: {text}...")
        else:
            print("  (aucun document pertinent)")
    print()


def test_chat_api():
    """Test 2 : appel a l'API chat (Flask doit tourner)."""
    print("=" * 60)
    print("TEST 2 - API Chat (necessite serveur lance)")
    print("=" * 60)

    import requests
    requests.packages.urllib3.disable_warnings()

    port = int(os.getenv("PORT", "5000"))
    use_ssl = os.getenv("FLASK_SSL", "0") == "1"
    scheme = "https" if use_ssl else "http"
    url = f"{scheme}://127.0.0.1:{port}/api/chat"
    api_key = os.getenv("API_KEY")
    if not api_key:
        print("API_KEY non configuree dans .env - test chat ignore.")
        return

    test_questions = [
        "Quelle est l'organisation de l'ENI-ABT ?",
        "Quels sont les objectifs de la formation continue ?",
    ]

    for q in test_questions:
        print(f"\nQuestion: {q}")
        try:
            r = requests.post(
                url,
                json={"message": q},
                headers={"Content-Type": "application/json"},
                timeout=60,
                verify=False if use_ssl else True,
            )
            if r.status_code == 200:
                data = r.json()
                reply = data.get("reply", "")
                print(f"  Reponse ({len(reply)} car.):")
                for line in (reply[:500] + ("..." if len(reply) > 500 else "")).split("\n")[:8]:
                    print(f"    {line}")
            else:
                print(f"  Erreur HTTP {r.status_code}: {r.text[:200]}")
        except requests.exceptions.ConnectionError:
            print("  Serveur non accessible (lancez: python app.py)")
            break
        except Exception as e:
            print(f"  Exception: {e}")
    print()


def main():
    print("\nTests du chatbot ENI-ABT\n")
    test_kb_search()
    test_chat_api()
    print("Tests termines.\n")


if __name__ == "__main__":
    main()
