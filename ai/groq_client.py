"""The only module that talks to Groq. Every failure becomes an AIError."""
import logging

import config


class AIError(Exception):
    """An error with a message that is safe and useful to show the user."""


class GroqClient:
    def __init__(self, session_key=None):
        self._session_key = session_key
        self._client = None  # created on first use

    def ask(self, messages, response_format):
        """Send messages and return the reply text. Blocks: use a thread."""
        try:
            import groq
        except ImportError:
            raise AIError("The groq package is not installed. "
                          "Run: pip install -r requirements.txt")

        api_key = self._session_key or config.setting("GROQ_API_KEY")
        if not api_key:
            raise AIError("No API key found. Click Connect Groq "
                          "in the chat header.")
        try:
            if self._client is None:
                self._client = groq.Groq(api_key=api_key,
                                         base_url="https://api.groq.com",
                                         timeout=config.TIMEOUT_SECONDS,
                                         max_retries=config.MAX_RETRIES)
            response = self._client.chat.completions.create(
                model=config.MODEL,
                messages=messages,
                response_format=response_format,
                max_completion_tokens=config.MAX_REPLY_TOKENS,
                **config.MODEL_OPTIONS)
            reply = (response.choices[0].message.content or "").strip()
        # Order matters: a timeout is also a kind of connection error.
        except groq.AuthenticationError:
            raise self._fail("Groq rejected the API key. Check .env.")
        except groq.RateLimitError:
            raise self._fail("Groq's usage limit was reached. Try again later.")
        except groq.APITimeoutError:
            raise self._fail("Groq took too long to answer. Try again.")
        except groq.APIConnectionError:
            raise self._fail("I can't reach Groq. Check your internet connection.")
        except groq.NotFoundError:
            raise self._fail(f"Groq does not offer the model '{config.MODEL}'.")
        except groq.BadRequestError:
            raise self._fail("Groq couldn't produce a valid plan. Try rephrasing.")
        except groq.APIStatusError as error:
            raise self._fail(f"Groq returned an error ({error.status_code}).")
        except Exception as error:
            raise self._fail(f"Unexpected problem: {type(error).__name__}.")
        if not reply:
            raise self._fail("Groq sent an empty reply. Try again.")
        return reply

    @staticmethod
    def _fail(message):
        # Only our own message is logged: never the key or the conversation.
        logging.warning(message)
        return AIError(message)
