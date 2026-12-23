"""Offline regression tests. No network, model loading or Forge launch."""
import importlib
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# The extension's own localization normally requires the host.
fake_lang = types.ModuleType("scripts.physton_prompt.get_lang")
fake_lang.get_lang = lambda key, *a, **k: key
sys.modules[fake_lang.__name__] = fake_lang
try:
    import requests
except ImportError:
    requests = types.ModuleType("requests")
    requests.RequestException = type("RequestException", (Exception,), {})
    requests.get = Mock()
    requests.post = Mock()
    requests.Session = Mock()
    sys.modules["requests"] = requests

from scripts.physton_prompt import translate as dispatch
from scripts.physton_prompt import get_translate_apis as catalog
from scripts.physton_prompt.translator import web_translators as web
from scripts.physton_prompt.translator import mymemory_translator as mm
from scripts.physton_prompt.translator.deepl_translator import DeeplTranslator


def response(payload=None, status=200, raw=None):
    r = Mock(status_code=status, headers={}, url="https://translate.google.com/")
    r.json.return_value = payload
    r.text = raw if raw is not None else json.dumps(payload)
    return r


def google_response(text=None, *, status=200, raw=None):
    if raw is None:
        payload = [None, [[[text]]]]
        record = json.dumps([["wrb.fr", "MkEWBc",json.dumps(payload, ensure_ascii=False)]], ensure_ascii=False)
        raw = ")]}'\n\n" + str(len(record.encode("utf-8"))) + "\n" + record + "\n"
    return response(status=status, raw=raw)


def google_session():
    session=Mock()
    session.get.return_value=response(raw='<html><script>window.WIZ_global_data = {"cfb2h":"current_build","FdrFJe":"current_session"};</script></html>')
    return session


def google_request_parts(kwargs):
    record=json.loads(kwargs['data']['f.req'])[0][0]
    assert record[0]=='MkEWBc'
    args=json.loads(record[1])
    assert args[1]==[1], args
    return args[0]


class TranslationTests(unittest.TestCase):
    def setUp(self):
        dispatch.caches.clear()
        web._GOOGLE_BLOCKED = 0
        web._GOOGLE_LAST = 0
        web._GOOGLE_BLOCK_REASON = ""
        web._GOOGLE_SESSION = None
        web._GOOGLE_SESSION_CREATED = 0
        web._GOOGLE_RPC_PARAMS = {}
        web._YANDEX_BLOCKED = 0
        mm._BLOCKED = 0

    def test_catalog(self):
        c = catalog.get_translate_apis(True)
        self.assertEqual(c['default'], 'google_free')
        self.assertEqual({i['key'] for g in c['apis'] for i in g['children'] if not i.get('hidden')},
                         set(dispatch._PROVIDERS))
        self.assertTrue(next(i for g in c['apis'] for i in g['children'] if i['key']=='openai')['hidden'])
        for key in ('google_free','deepl','mbart50'):
            self.assertEqual(catalog.normalize_translate_api(key), key)
        self.assertEqual(catalog.privacy_translate_api_config('translateApi','alibaba_free'),'google_free')
        self.assertEqual(catalog.normalize_translate_api('myMemory'), 'myMemory_free')
        self.assertIsNone(catalog.normalize_translate_api(None))

    def test_old_secrets_stay_masked(self):
        self.assertEqual(catalog.privacy_translate_api_config('translate_api.amazon', {'api_key_secret':'secret123'}),
                         {'api_key_secret':'secret***'})
        self.assertEqual(catalog.privacy_translate_api_config('chatgpt_key', {'api_key':'secret123'}),
                         {'api_key':'secret***'})
        with patch.object(catalog.Storage,'get',return_value={'api_key':'secret123'}):
            self.assertEqual(catalog.unprotected_translate_api_config('chatgpt_key', {'api_key':'secret***'}),
                             {'api_key':'secret123'})

    def test_old_paid_rejected(self):
        for key in ('openai','amazon','yandex','google','alibaba'):
            self.assertFalse(dispatch.translate('text','en_US','ru_RU',key)['success'])

    def test_tag_order_dedup_empty_and_protected_syntax(self):
        def batch(self, texts):
            self_test.assertEqual(texts, ['red hair','blue eyes'])
            return ['рыжие волосы','голубые глаза']
        self_test = self
        texts = ['red hair', '(blue eyes:1.2)', '<lora:example:0.8>', 'red hair',
                 '', '  ', '__wildcard__', 'BREAK', 'AND']
        with patch.object(web.GoogleWebTranslator,'translate_batch',batch):
            result = dispatch.translate(texts,'en_US','ru_RU','google_free')
        self.assertTrue(result['success'], result)
        self.assertEqual(result['translated_text'], ['рыжие волосы','(голубые глаза:1.2)',
             '<lora:example:0.8>','рыжие волосы','','  ','__wildcard__','BREAK','AND'])
        with patch.object(web.GoogleWebTranslator,'translate_batch',side_effect=AssertionError('cache miss')):
            self.assertEqual(dispatch.translate(texts,'en_US','ru_RU','google_free')['translated_text'],result['translated_text'])

    def test_plain_long_prompt_stays_whole(self):
        plain = 'A woman in a park, looking toward a tree, under an overcast sky.'
        def batch(self, parts):
            assert parts == [plain]
            return ['Описание']
        with patch.object(web.GoogleWebTranslator,'translate_batch',batch):
            self.assertEqual(dispatch.translate(plain,'en_US','ru_RU','google_free')['translated_text'],'Описание')

    def test_russian_to_english(self):
        session=google_session()
        session.post.return_value=google_response('long hair')
        with patch.object(web.requests,'Session',return_value=session) as factory:
            got = dispatch.translate(['длинные волосы'],'ru_RU','en_US','google_free')
            self.assertEqual(got['translated_text'], ['long hair'])
            factory.assert_called_once()
            self.assertEqual(session.get.call_args.args[0],'https://translate.google.com/')
            self.assertEqual(session.post.call_args.args[0],'https://translate.google.com/_/TranslateWebserverUi/data/batchexecute')
            self.assertEqual(google_request_parts(session.post.call_args.kwargs),['длинные волосы','ru','en',True])
            self.assertEqual(session.post.call_args.kwargs['params']['bl'],'current_build')
            self.assertEqual(session.post.call_args.kwargs['params']['f.sid'],'current_session')
            self.assertEqual(session.post.call_args.kwargs['headers']['Origin'],'https://translate.google.com')

    def test_google_reuses_session_and_does_not_use_old_get_endpoint(self):
        session=google_session()
        session.post.side_effect=[google_response('лес'), google_response('река')]
        with patch.object(web.requests,'Session',return_value=session) as factory, patch.object(web.requests,'get') as old_get, patch.object(web.time,'sleep'):
            self.assertEqual(dispatch.translate('forest','en_US','ru_RU','google_free')['translated_text'],'лес')
            self.assertEqual(dispatch.translate('river','en_US','ru_RU','google_free')['translated_text'],'река')
            factory.assert_called_once()
            session.get.assert_called_once()
            self.assertEqual(session.post.call_count,2)
            old_get.assert_not_called()

    def test_google_refreshes_only_normal_expired_session(self):
        first=google_session()
        first.post.return_value=google_response('лес')
        second=google_session()
        second.post.return_value=google_response('река')
        with patch.object(web.requests,'Session',side_effect=[first,second]) as factory, patch.object(web.time,'sleep'):
            self.assertEqual(dispatch.translate('forest','en_US','ru_RU','google_free')['translated_text'],'лес')
            web._GOOGLE_SESSION_CREATED-=web._GOOGLE_SESSION_TTL+1
            web._GOOGLE_BLOCKED=web.time.monotonic()+120
            self.assertFalse(dispatch.translate('river','en_US','ru_RU','google_free')['success'])
            self.assertEqual(factory.call_count,1)
            first.close.assert_not_called()
            web._GOOGLE_BLOCKED=0
            self.assertEqual(dispatch.translate('river','en_US','ru_RU','google_free')['translated_text'],'река')
            first.close.assert_called_once()
            self.assertEqual(factory.call_count,2)

    def test_google_does_not_accept_consent_or_follow_foreign_redirect(self):
        for location in ('https://consent.google.com/m?continue=x','https://example.com/'):
            web._GOOGLE_SESSION=None
            session=google_session()
            r=response(status=302)
            r.headers={'Location': location}
            session.get.return_value=r
            with patch.object(web.requests,'Session',return_value=session), patch.object(web.time,'sleep'):
                got=dispatch.translate('forest','en_US','ru_RU','google_free')
                self.assertFalse(got['success'])
                session.get.assert_called_once()
                session.post.assert_not_called()
                session.close.assert_called_once()

    def test_google_session_follows_same_host_redirect_and_uses_current_metadata(self):
        session=google_session()
        initial=Mock(status_code=302,headers={'Location':'/?hl=en'})
        session.get.side_effect=[initial,session.get.return_value]
        session.post.return_value=google_response('лес')
        with patch.object(web.requests,'Session',return_value=session):
            self.assertEqual(dispatch.translate('forest','en_US','ru_RU','google_free')['translated_text'],'лес')
            self.assertEqual(session.get.call_count,2)
            self.assertEqual(session.get.call_args.args[0],'https://translate.google.com/?hl=en')

    def test_incomplete_is_atomic(self):
        with patch.object(web.GoogleWebTranslator,'translate_batch',return_value=['one']):
            got = dispatch.translate(['first','second'],'en_US','ru_RU','google_free')
        self.assertFalse(got['success'])
        self.assertEqual(got['translated_text'],'')
        self.assertFalse(dispatch.caches)

    def test_google_rate_limit_not_circumvented(self):
        session=google_session()
        session.get.return_value=response(status=429)
        with patch.object(web.requests,'Session',return_value=session) as factory:
            first=dispatch.translate('long hair','en_US','ru_RU','google_free')
            self.assertFalse(first['success'])
            self.assertIn('HTTP 429 (session)', first['message'])
            self.assertFalse(dispatch.translate('blue eyes','en_US','ru_RU','google_free')['success'])
            factory.assert_called_once()
            session.get.assert_called_once()
            session.post.assert_not_called()

    def test_google_batch_reduces_requests_and_preserves_order(self):
        texts = ["landscape tag " + str(i) for i in range(25)]
        translated = ["описание " + str(i) for i in range(25)]
        session=google_session()
        def reply(url, **kwargs):
            query, source, target, _ = google_request_parts(kwargs)
            self.assertEqual((source,target),('en','ru'))
            self.assertLessEqual(web._utf16_units(query),4500)
            out=query
            for source, target in reversed(list(zip(texts, translated))):
                out=out.replace(source,target)
            return google_response(out)
        session.post.side_effect=reply
        with patch.object(web.requests,'Session',return_value=session), patch.object(web.time,'sleep'):
            got = dispatch.translate(texts, 'en_US', 'ru_RU', 'google_free')
            self.assertTrue(got['success'], got)
            self.assertEqual(got['translated_text'], translated)
            self.assertEqual(session.post.call_count, 1)
            session.get.assert_called_once()
            before = session.post.call_count
            self.assertEqual(dispatch.translate(texts,'en_US','ru_RU','google_free')['translated_text'], translated)
            self.assertEqual(session.post.call_count, before)

    def test_google_batch_rejects_missing_or_reordered_boundary(self):
        session=google_session()
        for result in ('⟦0000⟧ первый ⟦0002⟧', '⟦0001⟧ второй ⟦0000⟧ первый ⟦0002⟧',
                       '⟦0000⟧ ⟦0001⟧ второй ⟦0002⟧'):
            session.post.return_value=google_response(result)
            with self.subTest(result=result), patch.object(web.requests,'Session',return_value=session), patch.object(web.time,'sleep'):
                got = dispatch.translate(['first','second'],'en_US','ru_RU','google_free')
                self.assertFalse(got['success'])
                self.assertFalse(dispatch.caches)
        self.assertEqual(web._marked_output('⟦ 0000 ⟧ один, два\n⟦0001⟧ три\n⟦0002⟧',2), ['один, два','три'])

    def test_google_batch_stops_at_429_and_honors_retry_after(self):
        blocked = google_response(status=429)
        blocked.headers = {'Retry-After':'180'}
        session=google_session()
        session.post.return_value=blocked
        with patch.object(web.requests,'Session',return_value=session), patch.object(web.requests,'post') as alternative, patch.object(web.time,'sleep'):
            first=dispatch.translate(['keyword '+str(i) for i in range(100)],'en_US','ru_RU','google_free')
            self.assertFalse(first['success'])
            self.assertIn('HTTP 429 (translation)',first['message'])
            self.assertGreater(web._GOOGLE_BLOCKED-web.time.monotonic(),179)
            got=dispatch.translate('another tag','en_US','ru_RU','google_free')
            self.assertFalse(got['success'])
            self.assertIn('cooldown',got['message'])
            self.assertEqual(session.get.call_count,1)
            self.assertEqual(session.post.call_count,1)
            alternative.assert_not_called()

    def test_batch_marker_literal_and_long_segments_are_not_combined(self):
        long = 'paragraph ' * 470
        self.assertEqual(list(web._google_batches(['first','⟦0001⟧ literal',long,'last'])),
            [['first'],['⟦0001⟧ literal'],[long],['last']])

    def test_google_packet_limit_uses_utf16_and_count(self):
        tags=['paint '+('🌲'*120)+str(i) for i in range(90)]
        packets=list(web._google_batches(tags))
        self.assertEqual([x for p in packets for x in p],tags)
        self.assertTrue(all(len(p)<=32 and web._utf16_units(web._marked_text(p))<=4500 for p in packets))

    def test_google_web_parser(self):
        payload = [None, [[['рыжие волосы']]]]
        raw = ")]}'\n123\n" + json.dumps([["wrb.fr", "MkEWBc",json.dumps(payload)]])
        self.assertEqual(web._parse_google_web(raw),'рыжие волосы')

    def test_google_web_parser_joins_multiple_translated_pieces(self):
        payload=[None, [[['',None,None,None,None,[['первый'],['второй'],[', третий']]],['следующий']]]]
        raw=")]}'\n321\n" + json.dumps([["wrb.fr","MkEWBc",json.dumps(payload)]])
        self.assertEqual(web._parse_google_web(raw),'первый второй, третий\nследующий')

    def test_yandex_direction_and_block(self):
        with patch.object(web.requests,'post',return_value=response([{'text':'blue eyes','to':'en'}])):
            self.assertEqual(dispatch.translate('голубые глаза','ru_RU','en_US','yandex_free')['translated_text'],'blue eyes')
        with patch.object(web.requests,'post',return_value=response([{'text':'something','to':'de'}])), patch.object(web.time,'sleep'):
            self.assertFalse(dispatch.translate('волосы','ru_RU','en_US','yandex_free')['success'])
        with patch.object(web.requests,'post',return_value=response(status=403)) as post, patch.object(web.time,'sleep'):
            self.assertFalse(dispatch.translate('красные волосы','ru_RU','en_US','yandex_free')['success'])
            self.assertFalse(dispatch.translate('синие волосы','ru_RU','en_US','yandex_free')['success'])
            self.assertEqual(post.call_count, 1)

    def test_mymemory_byte_limit(self):
        text = 'длинные волосы ' * 80
        chunks = list(mm._parts(text))
        self.assertEqual(''.join(chunks),text)
        self.assertTrue(all(len(x.encode())<=500 for x in chunks))
        with patch.object(mm.requests,'get',return_value=response({'responseStatus':200,'responseData':{'translatedText':'hair'}})), patch.object(mm.time,'sleep'):
            self.assertTrue(dispatch.translate('волосы','ru_RU','en_US','myMemory_free')['success'])

    def test_deepl_free_only_batch_cap(self):
        api=DeeplTranslator().set_from_lang('en_US').set_to_lang('ru_RU')
        with self.assertRaises(ValueError):
            api.set_api_config({'api_key':'paid'}).translate('text')
        api.set_api_config({'api_key':'test:fx'})
        def reply(url, **kwargs):
            self.assertEqual(url,'https://api-free.deepl.com/v2/translate')
            self.assertEqual(kwargs['json']['source_lang'],'EN')
            self.assertLessEqual(len(kwargs['json']['text']),50)
            return response({'translations':[{'text':x} for x in kwargs['json']['text']]})
        with patch('scripts.physton_prompt.translator.deepl_translator.requests.post',side_effect=reply) as post:
            values = [str(x) for x in range(101)]
            self.assertEqual(api.translate_batch(values), values)
            self.assertEqual(post.call_count,3)


if __name__ == '__main__':
    unittest.main()
