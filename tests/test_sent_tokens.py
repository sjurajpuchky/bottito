import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from dbase import (
    Base,
    SentToken,
    claim_token_mint,
    mark_token_sent,
    remove_user,
    release_token_claim,
    User,
)


class SentTokenTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_sent_mint_cannot_be_claimed_twice(self):
        with self.session_factory() as session:
            self.assertTrue(claim_token_mint(session, "Mint111"))
            mark_token_sent(session, "Mint111")

        with self.session_factory() as session:
            self.assertFalse(claim_token_mint(session, "Mint111"))
            token = session.execute(
                select(SentToken).where(SentToken.mint == "Mint111")
            ).scalar_one()
            self.assertEqual(token.status, "sent")
            self.assertIsNotNone(token.sent_at)

    def test_failed_delivery_releases_mint_for_retry(self):
        with self.session_factory() as session:
            self.assertTrue(claim_token_mint(session, "Mint222"))
            release_token_claim(session, "Mint222")
            self.assertTrue(claim_token_mint(session, "Mint222"))

    def test_stale_processing_claim_can_be_reclaimed(self):
        with self.session_factory() as session:
            self.assertTrue(claim_token_mint(session, "Mint333"))
            token = session.get(SentToken, "Mint333")
            token.claimed_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
            session.commit()

        with self.session_factory() as session:
            self.assertTrue(
                claim_token_mint(session, "Mint333", claim_ttl=timedelta(minutes=30))
            )

    def test_remove_user_deletes_forbidden_telegram_account(self):
        with self.session_factory() as session:
            session.add(User(id=12345, chat_id=12345, username="blocked-user"))
            session.commit()

            self.assertTrue(remove_user(session, 12345))
            self.assertIsNone(session.get(User, 12345))
            self.assertFalse(remove_user(session, 12345))


if __name__ == "__main__":
    unittest.main()
