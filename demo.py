"""Démonstration en ligne de commande des agents de vente et de support."""

import asyncio

from assurema_ia import AgentAPI


async def demo():
    api = AgentAPI()

    print("=" * 60)
    print("DÉMONSTRATION DES AGENTS IA - VENTE & SUPPORT")
    print("=" * 60)

    print("\n📞 SCÉNARIO VENTE :")
    print("-" * 40)

    user_id = "user_vente_1"
    for message in [
        "Bonjour, je cherche une solution pour mon entreprise",
        "Mon budget est d'environ 500€ par mois",
        "Nous voulons démarrer le plus vite possible, dès ce trimestre",
        "C'est moi qui prends la décision finale",
        "Je veux une démonstration",
    ]:
        response = await api.chat_full(user_id, message)
        print(f"🧑 {message}")
        print(f"🤖 {response['agent_name']} (Vente): {response['message']}\n")

    print("\n🔧 SCÉNARIO SUPPORT :")
    print("-" * 40)

    user_id = "user_support_1"
    for message in [
        "Bonjour, j'ai un problème urgent avec mon compte",
        "Je n'arrive pas à me connecter, j'ai un message d'erreur",
        "Oui merci, ça fonctionne maintenant !",
    ]:
        response = await api.chat_full(user_id, message)
        print(f"🧑 {message}")
        print(f"🤖 {response['agent_name']} (Support): {response['message']}\n")

    print("\n📊 MÉTRIQUES :")
    print("-" * 40)
    for key, value in api.get_metrics().items():
        print(f"  {key}: {value}")

    print("\n" + "=" * 60)
    print("DÉMONSTRATION TERMINÉE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(demo())
