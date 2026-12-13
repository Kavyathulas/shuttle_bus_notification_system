"""Optional friendlier wording of the answer card, using your own Gemini key.

Off unless the page's "AI wording" box is ticked. Runs on the server only. Sends
the final facts (instruction, reason, route, departure) and nothing else: no
names, record IDs, emails or notes. A reply that changes a fact is thrown away
and the template text stays. The key is never printed, logged or sent to the page.
"""
import json
import os
import re
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = 'gemini-flash-latest'
URL = 'https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent'
PROMPT = ('Rewrite these facts as at most two short, friendly sentences to the rider. '
          'Copy the instruction, route and departure time exactly. Add no other information, '
          'no advice and no warnings.\n')
# The only words a reply may add to the facts. There is deliberately no "not",
# "instead", "cancel", "delayed", "wait" or "stay" here.
FILLER = set('''a an the please your you is are its it s on at to for of from and so as with
bus route gate leaves departs departure time today now head walk make way board boarding
hi hello there here this that both because since just right good morning confirm confirms confirmed
should can will be has have shows show transport sheet staff then ll re'''.split())


def setting(name):
    """From the environment, else from .env beside this file."""
    value = os.environ.get(name)
    if value:
        return value.strip()
    try:
        lines = (HERE / '.env').read_text(encoding='utf-8-sig').splitlines()
    except (OSError, UnicodeError):
        return None
    for line in lines:
        key, _, value = line.partition('=')
        if key.strip() == name and value.strip():
            return value.strip().strip('"\'')
    return None


def facts_for(card):
    """What may leave this computer, or None when AI wording is not used at all."""
    if card.get('state') not in ('go', 'stay') or not (card.get('route') and card.get('departure')):
        return None  # warnings are always shown in their exact template words
    return {'instruction': card['headline'], 'reason': card['reason'],
            'route': card['route'], 'departure': card['departure']}


def words(text):
    return re.findall(r'[a-z]+|[0-9]+(?::[0-9]+)?|[^\x00-\x7f’—–]', text.lower())


def keeps_facts(reply, facts):
    """True only if the reply states the instruction, route and time, and nothing new."""
    flat = ' '.join(reply.lower().split())
    if len(flat) > 300 or '?' in flat:
        return False
    if any(facts[key].lower() not in flat for key in ('instruction', 'route', 'departure')):
        return False
    gate = re.search(r'[0-9]+', facts['instruction'])[0]
    if any(number != gate for number in re.findall(r'gate\s+([0-9]+)', flat)):
        return False
    allowed = FILLER | set(words(' '.join(facts.values())))
    return all(word in allowed for word in words(flat))


def call(key, facts):
    body = {'contents': [{'parts': [{'text': PROMPT + json.dumps(facts)}]}],
            'generationConfig': {'temperature': 0}}
    request = urllib.request.Request(
        URL % (setting('GEMINI_MODEL') or DEFAULT_MODEL), data=json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    with urllib.request.urlopen(request, timeout=10) as response:
        reply = json.load(response)
    return reply['candidates'][0]['content']['parts'][0]['text'].strip()


def wording(card):
    facts = facts_for(card)
    out = {'text': None, 'sent': False, 'facts': facts}
    if not facts:
        return dict(out, note='Warnings are always shown in the standard wording.')
    key = setting('GEMINI_API_KEY')
    if not key:
        return dict(out, note='No GEMINI_API_KEY in .env, so the standard wording is shown. Nothing was sent.')
    out['sent'] = True
    try:
        reply = call(key, facts)
    except Exception as error:  # the card must never fail because of this extra
        code = getattr(error, 'code', None)
        return dict(out, note='The AI service did not answer%s, so the standard wording is shown.'
                    % (' (HTTP %s)' % code if isinstance(code, int) else ''))
    if not keeps_facts(reply, facts):
        return dict(out, note='The AI reply changed or added something, so it was rejected.')
    return dict(out, text=reply, note='AI wording, checked against the facts.')
