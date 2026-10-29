"""Bounded text extraction. Never execute documents, macros, HTML or archive paths."""
import io
import json
import stat
import sys
import unicodedata
import zipfile
from pathlib import PurePosixPath

MAX_FILE=8*1024*1024
MAX_TEXT=80000
FORMATS={'.txt','.md','.csv','.json','.docx','.pdf','.png','.jpg','.jpeg','.webp'}

def archive(raw,docx=False):
    try:z=zipfile.ZipFile(io.BytesIO(raw))
    except (ValueError,zipfile.BadZipFile):raise ValueError('Archive illisible.')
    entries=z.infolist();names=set();total=0
    if len(entries)>(250 if docx else 30):raise ValueError('Trop d’entrées dans l’archive.')
    for entry in entries:
        name=unicodedata.normalize('NFC',entry.orig_filename);path=PurePosixPath(name)
        mode=entry.external_attr>>16
        if not name or '\\' in name or ':' in name or path.is_absolute() or '..' in path.parts or len(path.parts)>8 or any(ord(c)<32 for c in name) or name in names or (stat.S_IFMT(mode) not in {0,stat.S_IFREG,stat.S_IFDIR}):
            raise ValueError('Chemin, doublon ou lien interdit dans l’archive.')
        names.add(name);total+=entry.file_size
        if entry.flag_bits&1:raise ValueError('Archive chiffrée non prise en charge.')
        if entry.file_size>MAX_FILE or total>24*1024*1024 or entry.file_size>max(1,entry.compress_size)*200:
            raise ValueError('Archive trop volumineuse ou trop compressée.')
        if not docx and path.suffix.lower() in {'.zip','.tar','.gz','.7z','.rar','.bz2','.xz'}:
            raise ValueError('Les archives imbriquées ne sont pas prises en charge.')
    return z

def text_value(raw):
    try:text=raw.decode('utf-8-sig')
    except UnicodeError:raise ValueError('Texte non UTF-8 : exportez une copie UTF-8.')
    if any(ord(c)<32 and c not in '\n\r\t' for c in text):raise ValueError('Contenu binaire ou caractères de contrôle.')
    return text

def document(name,raw):
    suffix=PurePosixPath(name).suffix.lower()
    if suffix not in FORMATS:return {'status':'rejected','reason':'Format non pris en charge ; aucune lecture effectuée.','text':''}
    if len(raw)>MAX_FILE:raise ValueError('Fichier supérieur à 8 Mio.')
    status='ready';reason='Texte extrait ; mise en page et visuels non analysés.'
    if suffix in {'.png','.jpg','.jpeg','.webp'}:
        valid=(suffix=='.png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or (suffix in {'.jpg','.jpeg'} and raw.startswith(b'\xff\xd8\xff')) or (suffix=='.webp' and raw[:4]==b'RIFF' and raw[8:12]==b'WEBP')
        if not valid:raise ValueError('Signature d’image invalide.')
        return {'status':'reference','reason':'Image reçue, sans analyse visuelle ni OCR. Ajoutez une description pour l’exploiter.','text':''}
    if suffix=='.docx':
        import xml.etree.ElementTree as ET
        z=archive(raw,True)
        try:xml=z.read('word/document.xml')
        except KeyError:raise ValueError('Document DOCX sans corps lisible.')
        try:xml=xml.decode('utf-8-sig')
        except UnicodeError:raise ValueError('Corps DOCX non UTF-8 ; fournissez un export textuel.')
        if '<!DOCTYPE' in xml.upper() or '<!ENTITY' in xml.upper():raise ValueError('Entités XML interdites.')
        try:root=ET.fromstring(xml)
        except ET.ParseError:raise ValueError('Document DOCX mal formé.')
        ns='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        text='\n'.join(''.join(p.itertext()) for p in root.iter(ns+'p'))
        # Embedded media, headers, comments and tracked revisions are not a complete reading.
        if any(n.startswith(('word/media/','word/header','word/footer','word/comments')) for n in z.namelist()) or any(e.tag in {ns+'ins',ns+'del'} for e in root.iter()):status='partial'
        reason='Corps textuel seulement ; tableaux linéarisés, en-têtes, commentaires, révisions et images non interprétés.'
    elif suffix=='.pdf':
        from pypdf import PdfReader
        try:
            reader=PdfReader(io.BytesIO(raw),strict=True)
            if reader.is_encrypted:raise ValueError('PDF chiffré non pris en charge.')
            if len(reader.pages)>200:raise ValueError('PDF supérieur à 200 pages.')
            parts=[];empty=[]
            for i,page in enumerate(reader.pages):
                value=page.extract_text() or ''
                if not value.strip():empty.append(i+1)
                parts.append(value)
                if sum(map(len,parts))>MAX_TEXT:raise ValueError('Texte extrait supérieur à 80 000 caractères.')
            text='\n\n'.join(parts)
            if empty:status='partial';reason='Pages sans texte : '+', '.join(map(str,empty))+'. Images et mise en page non analysées ; pas d’OCR.'
        except ValueError:raise
        except Exception:raise ValueError('PDF illisible ; fournissez un export textuel.')
    else:
        text=text_value(raw)
        if suffix=='.json':
            try:json.loads(text)
            except (ValueError,RecursionError):raise ValueError('JSON mal formé.')
        reason='Texte UTF-8 lu ; le contenu reste une donnée fournie par l’utilisateur.'
    if len(text)>MAX_TEXT:raise ValueError('Texte extrait supérieur à 80 000 caractères.')
    if not text.strip():return {'status':'needs_transcription','reason':'Aucun texte exploitable. Fournissez une transcription ou un export textuel.','text':''}
    return {'status':status,'reason':reason,'text':text}

def parse(name,raw):
    import hashlib
    if len(raw)>MAX_FILE:raise ValueError('Fichier supérieur à 8 Mio.')
    if PurePosixPath(name).suffix.lower()=='.zip':
        z=archive(raw);members=[(e.filename,z.read(e)) for e in z.infolist() if not e.is_dir()]
    else:members=[(name,raw)]
    results=[]
    for label,data in members:
        try:item=document(label,data)
        except ValueError as exc:item={'status':'rejected','reason':str(exc),'text':''}
        results.append({**item,'name':label,'original_sha256':hashlib.sha256(data).hexdigest()})
    if not results:raise ValueError('Archive vide.')
    return results

if __name__=='__main__':
    import resource
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    if sys.platform!='darwin':resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    try:
        result=parse(sys.argv[1],sys.stdin.buffer.read(MAX_FILE+1))
        print(json.dumps({'entries':result},ensure_ascii=False))
    except Exception as exc:
        # No content or parser stack in logs / UI. Known validation messages only.
        print(json.dumps({'error':str(exc) if isinstance(exc,ValueError) else 'Fichier illisible ou extraction interrompue.'}))
