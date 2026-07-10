"""
Script d'administration : enregistre une nouvelle machine et génère son secret d'agent.

Le secret est affiché UNE SEULE FOIS dans le terminal. Copiez-le immédiatement
dans la configuration de l'agent (variable d'environnement AGENT_SECRET sur la
machine concernée), puis fermez le terminal. Il ne sera plus jamais récupérable
en clair depuis le serveur.

Usage :
    python -m scripts.register_machine MACHINE_A unswitched
    python -m scripts.register_machine MACHINE_B switched
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal, Base, engine
from app import models, security


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ("unswitched", "switched"):
        print(__doc__)
        sys.exit(1)

    name, feed_type_str = sys.argv[1], sys.argv[2]
    feed_type = (
        models.PowerFeedType.UNSWITCHED
        if feed_type_str == "unswitched"
        else models.PowerFeedType.SWITCHED
    )

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(models.Machine).filter(models.Machine.name == name).first()
        if existing:
            print(f"Erreur : une machine '{name}' existe déjà (id={existing.id}).")
            sys.exit(1)

        plaintext_secret = security.generate_agent_token()
        encrypted = security.encrypt_agent_secret(plaintext_secret)

        machine = models.Machine(
            name=name,
            feed_type=feed_type,
            api_token_encrypted=encrypted,
        )
        db.add(machine)
        db.commit()
        db.refresh(machine)

        print("=" * 70)
        print(f"Machine créée : {name} (id={machine.id}, type={feed_type.value})")
        print("SECRET (à copier maintenant, il ne sera plus jamais affiché) :")
        print(plaintext_secret)
        print("=" * 70)
        print("Configurez cet agent avec :")
        print(f"  export MACHINE_NAME=\"{name}\"")
        print(f"  export AGENT_SECRET=\"{plaintext_secret}\"")
    finally:
        db.close()


if __name__ == "__main__":
    main()
