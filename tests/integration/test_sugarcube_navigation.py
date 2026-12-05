"""Static macro edges must survive layout changes without executing story code."""
import tempfile
from pathlib import Path
import unittest
from twine_edge_overlap.application import run
from twine_edge_overlap.errors import FormatError
from twine_edge_overlap.formats.profile import parse,serialize,verify


class SugarCubeNavigationTests(unittest.TestCase):
    def document(self,body):
        return parse((':: A\n'+body+'\n:: B\nEnd\n:: C\nEnd\n').encode())

    def test_buttons_links_goto_and_markup_keep_occurrences_and_order(self):
        body='''[[B]]
<<button '<span title="x >> y">Avançar</span>' "C">>
<<set $score += 1>><</button>>
<<link "Go" 'B'>><</link>>
<<goto "C">>
<<button [[Go->B]]>><</button>>
<<link [[C<-Go]]>><</link>>
<<goto [[B]]>>
<<button "Local only">><<set $x to 1>><</button>>
<<link "External" "https://example.com">><</link>>'''
        doc=self.document(body)
        self.assertEqual(doc.edges,tuple(('A',target) for target in ('B','C','B','C','B','C','B')))
        self.assertTrue(doc.opaque)
        candidate=parse(serialize(doc,{n.id:(n.x+10,n.y+20) for n in doc.nodes}))
        verify(doc,candidate)
        self.assertIn(body.encode(),candidate.raw)

    def test_conditions_and_setters_are_preserved_without_evaluation(self):
        doc=self.document('<<set $x to 0>><<if $x>><<goto "B">><<else>><<goto "C">><</if>>')
        self.assertEqual(doc.edges,(('A','B'),('A','C')))
        self.assertTrue(doc.opaque)

    def test_comments_scripts_and_macro_strings_do_not_create_phantom_links(self):
        doc=self.document('''<!-- [[Missing]] <<goto "Missing">> -->
/* [[Missing]] */ /% <<goto "Missing">> %/
<<script>>const x = '[[Missing]]';<</script>>
<script>const x = '<<goto "Missing">>';</script>
<<set $text to "[[Missing]]">>
<<button '[[Missing]]' "B">><</button>>''')
        self.assertEqual(doc.edges,(('A','B'),))

    def test_dynamic_incomplete_and_missing_destinations_are_rejected(self):
        for body in ('<<goto $next>>','<<button "Go" $next>>',
                     '<<link "Go" `"B" + $suffix`>>','<<goto [[$next]]>>',
                     '<<goto "">>','<<goto "B"','<<goto "Missing">>'):
            with self.subTest(body=body),self.assertRaises(FormatError):
                self.document(body)

    def test_escaped_literal_destination(self):
        doc=self.document(r'<<goto "\u0042">>')
        self.assertEqual(doc.edges,(('A','B'),))

    def test_harlowe_navigation_is_still_rejected(self):
        with self.assertRaisesRegex(FormatError,'Harlowe'):
            self.document('(goto: "B")')

    def test_link_limit_counts_macro_occurrences(self):
        with self.assertRaisesRegex(FormatError,'300'):
            self.document('<<goto "B">>'*301)

    def test_publication_keeps_macro_body_and_original_file(self):
        raw=b':: A\n<<button "Go" "B">><<set $x to 1>><</button>>\n:: B\nEnd\n'
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'macro.twee'
            source.write_bytes(raw)
            # Runtime acquisition is independent of parsing; this layout is clean.
            result=run(source,runtime_provider=lambda:None)
            self.assertEqual(source.read_bytes(),raw)
            candidate=parse(result.path.read_bytes())
            self.assertEqual(candidate.edges,(('A','B'),))
            self.assertIn(raw.split(b'\n')[1],candidate.raw)
            self.assertEqual(result.status,'limitações')
