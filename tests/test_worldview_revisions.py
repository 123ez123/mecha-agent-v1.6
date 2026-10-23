import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement
from mecha_tools.pipeline import world_text


class WorldviewRevisionTests(unittest.TestCase):
    def test_final_display_keeps_insertions_excludes_deletions_and_reads_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'world.docx'
            d=Document(); para=d.add_paragraph('before ')
            ins=OxmlElement('w:ins'); run=OxmlElement('w:r'); text=OxmlElement('w:t')
            text.text='inserted fact'; run.append(text); ins.append(run); para._p.append(ins)
            deletion=OxmlElement('w:del'); run=OxmlElement('w:r'); text=OxmlElement('w:delText')
            text.text='deleted fact';run.append(text);deletion.append(run);para._p.append(deletion)
            para.add_run(' after')
            cell=d.add_table(rows=1, cols=1).cell(0,0);cell.text='table '
            ins=OxmlElement('w:ins');run=OxmlElement('w:r');text=OxmlElement('w:t')
            text.text='inserted table fact';run.append(text);ins.append(run);cell.paragraphs[0]._p.append(ins)
            d.save(p)
            actual=world_text(p)
            self.assertIn('before inserted fact after',actual)
            self.assertIn('table inserted table fact',actual)
            self.assertNotIn('deleted fact',actual)

    def test_plain_docx_and_text_are_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'plain.docx';d=Document();d.add_paragraph('plain');d.add_paragraph('')
            t=d.add_table(rows=1,cols=2);t.cell(0,0).text='left';t.cell(0,1).text='right';d.save(p)
            self.assertEqual(world_text(p),'plain\nleft | right')
            p=Path(folder)/'world.md';p.write_text('unchanged\n',encoding='utf-8')
            self.assertEqual(world_text(p),'unchanged\n')
