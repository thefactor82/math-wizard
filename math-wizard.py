import pygame 
import random 
import sys 
import os 
import json 
import re 
import math 
import webbrowser 
import shutil 
import ssl 
import tempfile 
import threading 
import traceback 
import urllib .request 
from datetime import datetime 
from collections import deque 
from fractions import Fraction 

if sys .platform =="win32":
    try :
        import ctypes 
        ctypes .windll .shcore .SetProcessDpiAwareness (2 )
    except Exception :
        pass 

def resource_path (relative ):
    return os .path .join (getattr (sys ,'_MEIPASS',os .path .dirname (os .path .abspath (__file__ ))),relative )

def app_base_dir ():
    if getattr (sys ,'frozen',False )and sys .platform =="darwin"and os .path .basename (os .path .dirname (os .path .dirname (sys .executable )))=="Contents":
        return os .path .normpath (os .path .join (os .path .dirname (sys .executable ),"..","..",".."))
    return os .path .dirname (sys .executable )if getattr (sys ,'frozen',False )else os .path .dirname (os .path .abspath (__file__ ))

def data_path (relative ):
    return os .path .join (app_base_dir (),relative )

def _write_log_file (path ,text ):
    if os .path .exists (path )and os .path .getsize (path )>LOG_MAX_BYTES :
        try :
            os .replace (path ,path +".old" )
        except OSError :
            pass
    with open (path ,"a",encoding ="utf-8" )as f :
        f .write (text )

def resolve_log_files ():
    if getattr (sys ,"frozen",False )and sys .platform =="darwin":
        home =os .path .expanduser ("~")
        candidates =[
            os .path .join (home ,"Library","Application Support","MathWizard","mathwizard.log"),
            os .path .join (home ,"Library","Logs","MathWizard","mathwizard.log"),
            os .path .join (app_base_dir (),"mathwizard.log"),
        ]
    else :
        candidates =[data_path ("mathwizard.log")]
    candidates .append (os .path .join (tempfile .gettempdir (),"mathwizard.log"))
    paths =[]
    for cand in candidates :
        if cand in paths :
            continue
        try :
            os .makedirs (os .path .dirname (cand ),exist_ok =True )
            with open (cand ,"a",encoding ="utf-8" )as f :
                pass
            paths .append (cand)
        except OSError :
            continue
    return paths or [candidates [0]]

def resolve_log_file ():
    return resolve_log_files ()[0]

LOG_FILES =resolve_log_files ()
LOG_FILE =LOG_FILES [0]
LOG_MAX_BYTES =512 *1024

def log_message (text ):
    # log generico del gioco: mai far esplodere il gioco per un problema di log
    try :
        stamp =datetime .now ().strftime ("%Y-%m-%d %H:%M:%S" )
        _write_log_file (LOG_FILE ,f"[{stamp }] {text }\n" )
    except Exception :
        pass

def log_critical (text ):
    # log di avvio/crash: scritto su tutti i percorsi disponibili
    stamp =datetime .now ().strftime ("%Y-%m-%d %H:%M:%S" )
    line =f"[{stamp }] {text }\n"
    for path in list (dict .fromkeys (LOG_FILES +[LOG_FILE])):
        try :
            _write_log_file (path ,line )
        except Exception :
            pass

def install_exception_logging ():
    default_hook =sys .excepthook
    def _excepthook (exc_type ,exc_value ,exc_tb ):
        if not issubclass (exc_type ,(SystemExit ,KeyboardInterrupt )):
            log_critical ("Eccezione non gestita:\n"+"".join (traceback .format_exception (exc_type ,exc_value ,exc_tb )))
        default_hook (exc_type ,exc_value ,exc_tb )
    sys .excepthook =_excepthook
    def _thread_excepthook (args ):
        log_critical ("Eccezione non gestita in thread:\n"+"".join (traceback .format_exception (args .exc_type ,args .exc_value ,args .exc_traceback )))
    threading .excepthook =_thread_excepthook

def resolve_profiles_dir ():
    candidates =[os .path .join (app_base_dir (),"profiles")]
    if getattr (sys ,"frozen",False )and sys .platform =="darwin":
        candidates .append (os .path .join (os .path .expanduser ("~"),"Library","Application Support","MathWizard","profiles"))
    for cand in candidates :
        try :
            os .makedirs (cand ,exist_ok =True )
            if os .access (cand ,os .W_OK ):
                return cand
        except OSError :
            continue
    return candidates [0]

PROFILES_DIR =resolve_profiles_dir ()

WIZARD_LIVES =3 
DEFAULT_TIMEOUT =12 
CHALLENGE_TIMEOUT =12
# limite minimo a cui il timeout puo' scendere nella modalita' storia/auto
MIN_STORY_TIMEOUT =5 
CHALLENGE_TOTAL_OPTIONS =(50 ,100 )
CHALLENGE_OPERATION_SYMBOLS ={"addizione":"+","sottrazione":"-","moltiplicazione":"\u00d7","divisione":":"}
# stati ridisegnati a ogni frame: senza eventi di input devono comunque animarsi
# (il disegno continuo e' indispensabile per i tooltip che contano il tempo sul mouse fermo)
ANIMATED_STATES =("splash","profile_select","game","story","player_exit","loading","options","options_auto","config_fixed","config_plus","celebration","challenge_config","challenge_result","leaderboard","session_log")
TOOLTIP_DELAY_MS =1000
TOOLTIP_PAD_X =24
TOOLTIP_PAD_Y =16
TOOLTIP_MAX_WIDTH =640
TOOLTIP_HOVER_PAD_X =16
TOOLTIP_HOVER_PAD_Y =10
OPTION_TOOLTIPS ={
"operazione":"Sceglie che tipo di operazione generare per le domande.",
"difficolta":"Scala da 1a a 5a elementare: sposta il punto di partenza dei numeri e la difficoltà dei calcoli usati nella storia.",
"livello_iniziale":"Da quale livello della storia partire. Il massimo disponibile cresce con i livelli già completati; a destra vedi il livello effettivo (difficoltà più livello iniziale).",
"timeout":"Tempo massimo per rispondere a una domanda, da 3 a 99 secondi. Quando scade la risposta viene contata come sbagliata e si passa alla domanda successiva.",
"pool_a":"Insieme dei numeri usati per il primo operando. In moltiplicazione ogni cella è un numero singolo; per le altre operazioni ogni cella copre un intervallo di 10 (per esempio 0-9). Le celle grigie non vengono usate.",
"pool_b":"Insieme dei numeri usati per il secondo operando, con la stessa logica del primo operando.",
"pool_c":"Insieme dei numeri usati per il terzo operando. Compare solo quando l'opzione Tre Operandi è attiva.",
"risultato_minimo":"Le domande con risultato inferiore a questo valore vengono scartate e rigenerate.",
"risultato_massimo":"Le domande con risultato superiore a questo valore vengono scartate e rigenerate.",
"riporto":"Percentuale (da 0 a 100) di domande di addizione che richiedono il riporto, come 8+7. Con 0% mai, con 100% sempre.",
"prestito":"Percentuale (da 0 a 100) di domande di sottrazione che richiedono il prestito, come 12-5. Con 0% mai, con 100% sempre.",
"risultato_intero":"Le operazioni danno sempre un risultato intero, senza decimali.",
"domande":"Numero di domande richieste per terminare il livello.",
"swap":"Attiva proprietà commutativa e scambia i due operandi: 3x5 diventa 5x3",
"missing_operand":"Invece di chiedere il risultato dell'operazione, mostra il risultato ma chiede uno degli operandi.",
"three_operands":"Tre operandi invece di due, con la precedenza normale: prima moltiplicazione e divisione, poi addizione e sottrazione.",
"mixed_ops":"Permette di richiedere operazioni con altri segni mischiate a quello scelto in precedenza.",
"inequalities":"Al posto del risultato mostra un confronto con < o >, a cui rispondere con Vero o Falso.",
"sfida_domande":"Determina quante domande proporre per la sfida",
"riduzione_timeout":"Se le risposte di un livello sono sufficientemente rapide, riduci di un secondo il timeout per il livello successivo",
}
LEADERBOARD_VISIBLE_ROWS =10
LEADERBOARD_PANE_W =1280
LEADERBOARD_ROW_H =46
LEADERBOARD_HEADER_H =44
LEADERBOARD_COL_RATIOS =(0.07 ,0.33 ,0.14 ,0.16 ,0.15 ,0.15 )
LEADERBOARD_FILTER_ORDER =("addizione","sottrazione","moltiplicazione","divisione")
LEADERBOARD_DEFAULT_OPERATION ="moltiplicazione"
CHALLENGE_LEADERBOARD_URL ="https://wqzeqsryoezralkbyfed.supabase.co/rest/v1/challenge_scores" 
CHALLENGE_LEADERBOARD_ANON_KEY ="sb_publishable_NgdMeZ80IMnuUydE-2WzSQ_Z4khBqiU" 
CANVAS_WIDTH =1920 
CANVAS_HEIGHT =1080 
WINDOWED_SIZES ={"1920x1080":(1920 ,1080 ),"1280x720":(1280 ,720 )}
FPS =60 
FONT_PATH ="fonts/DynaPuff.ttf"
SESSION_LOG_FONT_SIZE =20 
SESSION_LOG_MIN_FONT_SIZE =12 
SESSION_LOG_HEADERS =("Data/Ora","Modalità","Operazione","C/S","Dom./Liv.","T. medio","T. tot.","Dettagli","Errori")
SESSION_LOG_COL_RATIOS =(0.12 ,0.085 ,0.135 ,0.06 ,0.09 ,0.075 ,0.075 ,0.19 ,0.17 )

WHITE =(255 ,255 ,255 )
BLACK =(0 ,0 ,0 )
RED =(220 ,50 ,50 )
GREEN =(50 ,220 ,50 )
YELLOW =(255 ,255 ,0 )
GOLD =(255 ,215 ,0 )
GRAY =(100 ,100 ,100 )
DARK =(20 ,20 ,30 )
BG_DARK =(30 ,30 ,50 )
SEL_BLUE =(60 ,130 ,200 )

OPERATION_ALIASES ={
    "moltiplicazione":"multiplication",
    "multiplication":"multiplication",
    "addizione":"addition",
    "addition":"addition",
    "sottrazione":"subtraction",
    "subtraction":"subtraction",
    "divisione":"division",
    "division":"division",
}
OPERATION_LEGACY_NAMES ={
    "multiplication":"moltiplicazione",
    "addition":"addizione",
    "subtraction":"sottrazione",
    "division":"divisione",
}


def normalize_operation_name (value ):
    if value is None :
        return None 
    key =str (value ).strip () .lower ()
    return OPERATION_ALIASES .get (key ,key )


def legacy_operation_name (value ):
    normalized =normalize_operation_name (value )
    return OPERATION_LEGACY_NAMES .get (normalized ,normalized )


def operation_key_list ():
    return ["multiplication","addition","subtraction","division"]

GAME_STATE_SPLASH ="splash"
GAME_STATE_PROFILE_SELECT ="profile_select"
GAME_STATE_MENU ="menu"
GAME_STATE_OPTIONS ="options"
GAME_STATE_CONFIRM_DELETE ="confirm_delete"
GAME_STATE_PROGRESS ="progress"
GAME_STATE_OPTIONS_AUTO ="options_auto"
GAME_STATE_CONFIG_FIXED ="config_fixed"
GAME_STATE_CONFIG_PLUS ="config_plus"
GAME_STATE_GAME ="game"
GAME_STATE_GAME_OVER ="gameover"
GAME_STATE_LEVEL_COMPLETE ="level_complete"
GAME_STATE_PLAYER_EXIT ="player_exit"
GAME_STATE_STORY ="story"
GAME_STATE_LOADING ="loading"
GAME_STATE_TUTORIAL_PROMPT ="tutorial_prompt"
GAME_STATE_CELEBRATION ="celebration"
GAME_STATE_CHALLENGE_CONFIG ="challenge_config"
GAME_STATE_CHALLENGE_RESULT ="challenge_result"
GAME_STATE_LEADERBOARD ="leaderboard"
GAME_STATE_SESSION_LOG ="session_log"


def normalize_game_state (value ):
    if value is None :
        return None 
    if isinstance (value ,str ):
        return value .strip () .lower ()
    return value 

SCENE_PHASE_ENTER ="enter"
SCENE_PHASE_DIALOGUE ="dialogue"
SCENE_PHASE_EXIT ="exit"


def normalize_scene_phase (value ):
    if value is None :
        return None 
    if isinstance (value ,str ):
        return value .strip () .lower ()
    return value 


def normalize_story_entry (entry ):
    if not isinstance (entry ,dict ):
        return {"type":"text","text":str (entry )}
    normalized =dict (entry )
    if "type"in normalized and normalized ["type"]in ("livello","level"):
        normalized ["type"]="level"
    if "type"in normalized and normalized ["type"]in ("scena","scene"):
        normalized ["type"]="scene"
    if "type"in normalized and normalized ["type"]in ("testo","text"):
        normalized ["type"]="text"
    return normalized 


def story_level_index_for_initial_level (story_entries ,initial_level ):
    level_indices =[]
    for idx ,entry in enumerate (story_entries ):
        if normalize_story_entry (entry ) .get ("type")=="level":
            level_indices .append (idx )
    if not level_indices :
        return 0
    target =max (0 ,min (int (initial_level ),len (level_indices )-1 ))
    return level_indices [target ]


def parse_pool (val ):
    if isinstance (val ,list ):
        return val 
    if isinstance (val ,str ):
        result =[]
        for part in val .split (","):
            part =part .strip ()
            if "-"in part :
                a ,b =part .split ("-",1 )
                result .extend (range (int (a ),int (b )+1 ))
            else :
                result .append (int (part ))
        return result 
    return val 

def sanitize_profile_name (name ):
    if not isinstance (name ,str ):
        return None 
    name =name .strip ()
    if not name or name in (".",".."):
        return None 
    if "/"in name or "\\"in name :
        return None 
    return name if re .match (r"^[A-Za-z0-9_-]+$",name )else None 

def parse_version (text ):
    nums =re .findall (r"\d+",str (text ))
    return tuple (int (n )for n in nums )

def make_placeholder_surface (size ,color =(80 ,80 ,90 )):
    surf =pygame .Surface (size ,pygame .SRCALPHA )
    surf .fill (color )
    return surf 

def safe_load_image (path ,scale =None ,convert_alpha =True ):
    try :
        img =pygame .image .load (path )
        if convert_alpha :
            img =img .convert_alpha ()
        else :
            img =img .convert ()
        if scale is not None :
            if img .get_size ()!=scale :
                img =pygame .transform .scale (img ,scale )
        return img 
    except (pygame .error ,OSError )as e :
        print (f"Warning: unable to load image '{path }': {e }")
        return make_placeholder_surface (scale if scale is not None else (100 ,100 ))

def scale_to_fit (img ,box ):
    w ,h =img .get_size ()
    f =min (box [0 ]/w ,box [1 ]/h )
    nw =max (1 ,int (round (w *f )))
    nh =max (1 ,int (round (h *f )))
    return pygame .transform .smoothscale (img ,(nw ,nh ))


def load_json_file (path ):
    try :
        with open (path ,"r",encoding ="utf-8")as f :
            return json .load (f )
    except (OSError ,json .JSONDecodeError )as e :
        print (f"Warning: unable to load JSON '{path }': {e }")
        return None 


def save_json_file (path ,data ):
    try :
        dir_name =os .path .dirname (path )
        if dir_name :
            os .makedirs (dir_name ,exist_ok =True )
        with open (path ,"w",encoding ="utf-8")as f :
            json .dump (data ,f ,indent =2 )
    except OSError as e :
        print (f"Warning: unable to save JSON '{path }': {e }")


def normalize_pool_list (raw_pool ,length ):
    if isinstance (raw_pool ,str ):
        raw_pool =parse_pool (raw_pool )
    if isinstance (raw_pool ,list ):
        if all (isinstance (x ,bool )for x in raw_pool ):
            result =[bool (x )for x in raw_pool [:length ]]
            result +=[False ]*max (0 ,length -len (result ))
            return result 
        if all (isinstance (x ,int )for x in raw_pool ):
            pool =[False ]*length 
            for n in raw_pool :
                if 0 <=n <length :
                    pool [n ]=True 
            return pool 
    return [False ]*length 


def format_pool_compact (nums ):
    if not nums :
        return "[]"
    if all (isinstance (x ,int )for x in nums ):
        nums =sorted (set (nums ))
        parts =[]
        start =nums [0]
        end =nums [0]
        for n in nums [1:]:
            if n ==end +1 :
                end =n 
            else :
                parts .append (f"{start }-{end }"if start !=end else str (start ))
                start =end =n 
        parts .append (f"{start }-{end }"if start !=end else str (start ))
        return ",".join (parts )
    return str (nums )


def get_operation_symbol (operation ):
    if operation =="sottrazione":
        return "-"
    if operation =="addizione":
        return "+"
    if operation =="divisione":
        return ":"
    return "x"


def format_wrong_entry (a ,b ,c ,operation ,answer ):
    segno =get_operation_symbol (operation )
    if c is None :
        body =f"{a }{segno }{b }"
    else :
        body =f"{a }{segno }{b }{segno }{c }"
    if answer is None :
        return f"{body }=(nessuna risposta)"
    return f"{body }={answer }"


def format_wrong_entry_mixed (a ,b ,c ,op1 ,op2 ,answer ):
    s1 =get_operation_symbol (op1 )
    s2 =get_operation_symbol (op2 )
    body =f"{a }{s1 }{b }{s2 }{c }"
    if answer is None :
        return f"{body }=(nessuna risposta)"
    return f"{body }={answer }"


def format_total_time (seconds ):
    total =int (round (seconds ))
    if total <60 :
        return f"{total }s"
    return f"{total //60 }m {total %60 }s"


def fit_session_line (text ,max_w ,make_font ,max_size =SESSION_LOG_FONT_SIZE ,min_size =SESSION_LOG_MIN_FONT_SIZE ):
    for size in range (max_size ,min_size -1 ,-1 ):
        font =make_font (size )
        if font .size (text )[0 ]<=max_w :
            return font ,text 
    font =make_font (min_size )
    disp =text 
    while disp and font .size (disp +"...")[0 ]>max_w :
        disp =disp [:-1 ]
    return font ,disp .rstrip ()+"..."


def parse_session_line (line ):
    parts =[p .strip ()for p in str (line ).split (" | ")if p .strip ()]
    fields ={h :""for h in SESSION_LOG_HEADERS }
    if parts :
        fields ["Data/Ora"]=parts [0 ]
    if len (parts )>1 :
        fields ["Modalità"]=parts [1 ]
    if len (parts )>2 :
        fields ["Operazione"]=parts [2 ]
    correct =wrong =""
    details =[]
    for part in parts [3 :]:
        if ": "not in part :
            details .append (part )
            continue
        key ,val =part .split (": ",1 )
        key ,val =key .strip (),val .strip ()
        if key =="Corrette":
            correct =val
        elif key =="Sbagliate":
            wrong =val
        elif key =="Domande":
            fields ["Dom./Liv."]=val
        elif key =="Livello":
            if not fields ["Dom./Liv."]:
                fields ["Dom./Liv."]=val
            else :
                details .append (f"Liv: {val }")
        elif key =="Tempo medio":
            fields ["T. medio"]=val
        elif key =="Tempo totale":
            fields ["T. tot."]=val
        elif key =="Errori":
            fields ["Errori"]=val
        else :
            details .append (f"{key }: {val }")
    if correct or wrong :
        fields ["C/S"]=f"{correct or '0'}/{wrong or '0'}"
    if details :
        fields ["Dettagli"]=" | ".join (details )
    return fields


def new_profile_uuid ():
    return os .urandom (16 ).hex ()


def challenge_difficulty_step (total_questions ):
    if total_questions <=CHALLENGE_TOTAL_OPTIONS [0]:
        return 1 
    return 2 


def challenge_level_index (questions_asked ,total_questions ,levels_count ):
    if levels_count <=0 :
        return 0 
    step =challenge_difficulty_step (total_questions )
    return min (questions_asked //step ,levels_count -1 )


def build_challenge_report (name ,profile_uuid ,character ,operation ,total_questions ,correct ,wrong ,average_time ,total_time ,version ,created_at =None ):
    return {
    "created_at":created_at or datetime .now ().isoformat (timespec ="seconds") ,
    "name":name ,
    "uuid":profile_uuid ,
    "character":character ,
    "operation":operation ,
    "questions_total":int (total_questions ) ,
    "correct":int (correct ) ,
    "wrong":int (wrong ) ,
    "average_time":round (float (average_time ) ,2 ) ,
    "total_time":round (float (total_time ) ,2 ) ,
    "version":version ,
    }


def post_challenge_report (url ,payload ,anon_key =CHALLENGE_LEADERBOARD_ANON_KEY ,timeout =10 ):
    if not url :
        return False ,"Leaderboard non configurata" 
    body =json .dumps (payload ).encode ("utf-8")
    headers ={"Content-Type":"application/json","Prefer":"return=minimal"}
    if anon_key :
        headers ["apikey"]=anon_key 
        headers ["Authorization"]=f"Bearer {anon_key }"
    req =urllib .request .Request (url ,data =body ,headers =headers ,method ="POST")
    try :
        with urllib .request .urlopen (req ,timeout =timeout )as resp :
            if 200 <=resp .status <300 :
                return True ,"Risultato pubblicato" 
            return False ,f"Errore server ({resp .status })"
    except urllib .error .HTTPError as e :
        return False ,f"Errore server ({e .code })"
    except Exception as e :
        return False ,f"Invio non riuscito: {e }"


def fetch_challenge_leaderboard (url ,anon_key =CHALLENGE_LEADERBOARD_ANON_KEY ,questions_total =50 ,operation =None ,limit =1000 ,timeout =10 ):
    if not url :
        return False ,"Leaderboard non configurata"
    base =url .rstrip ("/")
    params ={"select":"*","questions_total":f"eq.{questions_total }","order":"correct.desc,total_time.asc","limit":limit }
    if operation :
        params ["operation"] =f"eq.{operation }"
    q =urllib .parse .urlencode (params )
    full =f"{base }?{q }"
    headers ={}
    if anon_key :
        headers ["apikey"]=anon_key
        headers ["Authorization"]=f"Bearer {anon_key }"
    req =urllib .request .Request (full ,headers =headers ,method ="GET")
    try :
        with urllib .request .urlopen (req ,timeout =timeout )as resp :
            if 200 <=resp .status <300 :
                data =json .loads (resp .read ().decode ("utf-8"))
                return True ,data if isinstance (data ,list )else []
            return False ,f"Errore server ({resp .status })"
    except urllib .error .HTTPError as e :
        log_message (f"leaderboard HTTP {e .code }: {e }" )
        return False ,f"Errore server ({e .code })"
    except Exception as e :
        msg =str (e )
        log_message (f"leaderboard errore: {type (e ).__name__}: {msg }" )
        if "getaddrinfo" in msg .lower ()or "connection error" in msg .lower ()or "errno 11001" in msg .lower ():
            return False ,"Connessione al server classifica non riuscita."
        return False ,f"Lettura non riuscita: {e }"


def dedupe_challenge_rows (rows ):
    best ={}
    for r in rows :
        uid =str (r .get ("uuid")or "")
        if not uid :
            continue
        cur =best .get (uid )
        if cur is None :
            best [uid ]=r
            continue
        rk =(r .get ("correct",0 ),-r .get ("total_time",0 ))
        ck =(cur .get ("correct",0 ),-cur .get ("total_time",0 ))
        if rk >ck :
            best [uid ]=r
    out =list (best .values ())
    out .sort (key=lambda r :(-r .get ("correct",0 ),r .get ("total_time",0 ),r .get ("name","")))
    return out


def calculate_result (a ,b ,operation ,integer_result =True ):
    if operation =="addizione":
        return a +b 
    if operation =="sottrazione":
        return a -b 
    if operation =="divisione":
        if b ==0 :
            return 0 
        return a //b if integer_result else a /b 
    return a *b 


def calculate_result3 (a ,b ,c ,operation ,integer_result =True ):
    if operation =="addizione":
        return a +b +c 
    if operation =="sottrazione":
        return a -b -c 
    if operation =="divisione":
        den =b *c 
        if den ==0 :
            return 0 
        return a //den if integer_result else a /den 
    return a *b *c 


def finite_decimal_places (a ,b ,max_places =2 ):
    if b ==0 :
        return None 
    frac =Fraction (a ,b )
    if frac .denominator ==1 :
        return 0 
    denom =frac .denominator 
    while denom %2 ==0 :
        denom //=2 
    while denom %5 ==0 :
        denom //=5 
    if denom !=1 :
        return None 
    for places in range (1 ,max_places +1 ):
        if (frac *10 **places ).denominator ==1 :
            return places 
    return None 


def is_answer_correct (risposta ,atteso ):
    if isinstance (atteso ,float )or isinstance (risposta ,float ):
        return abs (risposta -atteso )<1e-6 
    return risposta ==atteso 


def needs_carry (a ,b ):
    while a >0 or b >0 :
        if (a %10 +b %10 )>=10 :
            return True
        a //=10
        b //=10
    return False


def needs_borrow (a ,b ):
    while a >0 or b >0 :
        if a %10 <b %10 :
            return True
        a //=10
        b //=10
    return False


def select_operands (pool_a ,pool_b ,reinforce_queue ,operation ,integer_result =True ,min_value =None ,max_value =None ,carry_prob =None ,borrow_prob =None ):
    need_carry =None
    if carry_prob is not None and operation =="addizione":
        need_carry =random .random ()<carry_prob
    need_borrow =None
    if borrow_prob is not None and operation =="sottrazione":
        need_borrow =random .random ()<borrow_prob
    for _ in range (50 ):
        if operation =="divisione":
            a ,b ,from_queue =generate_division_operands (pool_a ,pool_b ,reinforce_queue ,integer_result )
        else :
            a ,b ,from_queue =generate_operands (pool_a ,pool_b ,reinforce_queue )
        if from_queue :
            return a ,b ,False,from_queue
        res =calculate_result (a ,b ,operation ,integer_result )
        if min_value is not None and res <min_value :
            continue
        if max_value is not None and res >max_value :
            continue
        if need_carry is not None and needs_carry (a ,b )!=need_carry :
            continue
        if need_borrow is not None and needs_borrow (a ,b )!=need_borrow :
            continue
        return a ,b ,False,False
    a ,b =random .choice (pool_a ),random .choice (pool_b )
    return a ,b ,True,False


def needs_carry3 (a ,b ,c ):
    while a >0 or b >0 or c >0 :
        if (a %10 +b %10 +c %10 )>=10 :
            return True
        a //=10
        b //=10
        c //=10
    return False


def needs_borrow3 (a ,b ,c ):
    while a >0 or b >0 or c >0 :
        if a %10 <(b %10 +c %10 ):
            return True
        a //=10
        b //=10
        c //=10
    return False


def generate_three_division_operands (pool_a ,pool_b ,reinforce_queue ,integer_result =True ,pool_c =None ):
    if reinforce_queue and random .random ()<0.4 :
        it =reinforce_queue .popleft ()
        if isinstance (it ,tuple )and len (it )==3 and it [1 ]!=0 and it [2 ]!=0 and it [0 ]%(it [1 ]*it [2 ])==0 :
            return it [0 ],it [1 ],it [2 ],True
    pool_c =pool_b if pool_c is None else pool_c 
    valid_b =[x for x in pool_b if x !=0 ]
    valid_c =[x for x in pool_c if x !=0 ]
    if not valid_b or not valid_c :
        return 1 ,1 ,1 ,False
    for _ in range (50 ):
        b =random .choice (valid_b )
        c =random .choice (valid_c )
        den =b *c
        if den ==0 :
            continue
        if integer_result :
            candidates =[x for x in pool_a if x >0 and x %den ==0 ]
            if candidates :
                return random .choice (candidates ),b ,c ,False
        else :
            return random .choice (pool_a ),b ,c ,False
    return min ((x for x in pool_a if x >0 ),default =1 ),1 ,1 ,False


def select_three_operands (pool_a ,pool_b ,reinforce_queue ,operation ,integer_result =True ,min_value =None ,max_value =None ,carry_prob =None ,borrow_prob =None ,pool_c =None ):
    pool_c =pool_b if pool_c is None else pool_c 
    need_carry =None
    if carry_prob is not None and operation =="addizione":
        need_carry =random .random ()<carry_prob
    need_borrow =None
    if borrow_prob is not None and operation =="sottrazione":
        need_borrow =random .random ()<borrow_prob
    if reinforce_queue and random .random ()<0.4 :
        it =None
        try :
            it =reinforce_queue .popleft ()
        except IndexError :
            it =None
        if isinstance (it ,tuple )and len (it )==3 :
            if operation =="divisione":
                if it [1 ]!=0 and it [2 ]!=0 and it [0 ]%(it [1 ]*it [2 ])==0 :
                    return it [0 ],it [1 ],it [2 ],False,True
            elif operation =="sottrazione":
                subt_res =it [0 ]-it [1 ]-it [2 ]
                if min_value is not None and subt_res <min_value :
                    pass
                elif max_value is not None and subt_res >max_value :
                    pass
                else :
                    return it [0 ],it [1 ],it [2 ],False,True
            else :
                return it [0 ],it [1 ],it [2 ],False,True
        if it is not None :
            reinforce_queue .appendleft (it )
    for _ in range (300 ):
        if operation =="divisione":
            a ,b ,c ,from_queue =generate_three_division_operands (pool_a ,pool_b ,deque (),integer_result ,pool_c =pool_c )
            if from_queue :
                return a ,b ,c ,False,True
        else :
            a =random .choice (pool_a )
            b =random .choice (pool_b )
            c =random .choice (pool_c )
        res =calculate_result3 (a ,b ,c ,operation ,integer_result )
        if min_value is not None and res <min_value :
            continue
        if max_value is not None and res >max_value :
            continue
        if need_carry is not None and needs_carry3 (a ,b ,c )!=need_carry :
            continue
        if need_borrow is not None and needs_borrow3 (a ,b ,c )!=need_borrow :
            continue
        return a ,b ,c ,False,False
    a ,b ,c =random .choice (pool_a ),random .choice (pool_b ),random .choice (pool_c )
    return a ,b ,c ,True,False


def apply_operation (x ,y ,op ):
    if op =="divisione":
        return x //y if y !=0 else 0
    if op =="moltiplicazione":
        return x *y
    if op =="sottrazione":
        return x -y
    return x +y


def mixed3_steps (a ,op1 ,b ,op2 ,c ):
    if op1 in ("moltiplicazione","divisione"):
        ab =apply_operation (a ,b ,op1 )
        res =apply_operation (ab ,c ,op2 )
        steps =[(op1 ,a ,b ,ab ),(op2 ,ab ,c ,res )]
    elif op2 in ("moltiplicazione","divisione"):
        bc =apply_operation (b ,c ,op2 )
        res =apply_operation (a ,bc ,op1 )
        steps =[(op2 ,b ,c ,bc ),(op1 ,a ,bc ,res )]
    else :
        ab =apply_operation (a ,b ,op1 )
        res =apply_operation (ab ,c ,op2 )
        steps =[(op1 ,a ,b ,ab ),(op2 ,ab ,c ,res )]
    return res ,steps


def mixed_result (a ,op1 ,b ,op2 ,c ):
    res ,_ =mixed3_steps (a ,op1 ,b ,op2 ,c )
    return res


def _mixed_bounds (cfg_map ,ops ):
    lo =max (cfg_map [op ].get ("risultato_minimo",0 )for op in ops )
    hi =min (cfg_map [op ].get ("risultato_massimo",199 )for op in ops )
    return lo ,hi


MIXED_PRECEDENCE =["moltiplicazione","divisione","addizione","sottrazione"]


def _mixed_weight (op ):
    try :
        return MIXED_PRECEDENCE .index (op )
    except ValueError :
        return len (MIXED_PRECEDENCE )


def _mixed_owner (op1 ,op2 ):
    return op1 if _mixed_weight (op1 )<=_mixed_weight (op2 )else op2


def _op_pool (cfg_map ,op ,kind ):
    pool =cfg_map [op ].get (kind ,[])
    if pool and isinstance (pool [0 ],bool ):
        return [n for n ,on in enumerate (pool )if on ]
    return list (pool )


def _choice (pool ):
    return random .choice (pool )if pool else 0


def _mixed2_ok (cfg_map ,need_carry ,need_borrow ,a ,op ,b ,a_pool ,b_pool ):
    if a not in a_pool or b not in b_pool :
        return False
    res =apply_operation (a ,b ,op )
    lo ,hi =_mixed_bounds (cfg_map ,(op ,))
    if lo >hi or res <lo or res >hi :
        return False
    if op =="divisione":
        if b ==0 or a %b !=0 :
            return False
    if op =="addizione":
        if need_carry is not None and needs_carry (a ,b )!=need_carry :
            return False
    if op =="sottrazione":
        if need_borrow is not None and needs_borrow (a ,b )!=need_borrow :
            return False
    return True


def _mixed3_ok (cfg_map ,need_carry ,need_borrow ,a ,op1 ,b ,op2 ,c ,a_pool ,b_pool ,c_pool ):
    if a not in a_pool or b not in b_pool or c not in c_pool :
        return False
    res ,steps =mixed3_steps (a ,op1 ,b ,op2 ,c )
    lo ,hi =_mixed_bounds (cfg_map ,(op1 ,op2 ))
    if lo >hi or res <lo or res >hi :
        return False
    for op ,left ,right ,_sr in steps :
        if op =="divisione":
            if right ==0 or left %right !=0 :
                return False
        elif op =="addizione":
            if need_carry is not None and needs_carry (left ,right )!=need_carry :
                return False
        elif op =="sottrazione":
            if need_borrow is not None and needs_borrow (left ,right )!=need_borrow :
                return False
    return True


def select_mixed_pair (reinforce_queue ,ops ,cfg_map ,prev =None ):
    need_carry =None
    if "addizione"in ops :
        need_carry =random .random ()<cfg_map ["addizione"].get ("riporto",0 )/100
    need_borrow =None
    if "sottrazione"in ops :
        need_borrow =random .random ()<cfg_map ["sottrazione"].get ("prestito",0 )/100
    if reinforce_queue and random .random ()<0.4 :
        it =None
        try :
            it =reinforce_queue .popleft ()
        except IndexError :
            it =None
        if isinstance (it ,tuple )and len (it )==2 :
            a ,b =it
            for op in ops :
                if _mixed2_ok (cfg_map ,need_carry ,need_borrow ,a ,op ,b ,_op_pool (cfg_map ,op ,"pool_a"),_op_pool (cfg_map ,op ,"pool_b")):
                    return a ,b ,op ,False,True
        if it is not None :
            reinforce_queue .appendleft (it )
    for _ in range (300 ):
        op =random .choice (ops )
        a_pool =_op_pool (cfg_map ,op ,"pool_a")
        b_pool =_op_pool (cfg_map ,op ,"pool_b")
        a =_choice (a_pool )
        b =_choice (b_pool )
        if prev is not None and (a ,b )==prev :
            continue
        if _mixed2_ok (cfg_map ,need_carry ,need_borrow ,a ,op ,b ,a_pool ,b_pool ):
            return a ,b ,op ,False,False
    op =random .choice (ops )
    a_pool =_op_pool (cfg_map ,op ,"pool_a")
    b_pool =_op_pool (cfg_map ,op ,"pool_b")
    a =random .choice (a_pool )if a_pool else 0
    b =1 if op =="divisione"else (random .choice (b_pool )if b_pool else 0)
    return a ,b ,op ,True,False


def select_mixed_triple (reinforce_queue ,ops ,cfg_map ,prev =None ):
    need_carry =None
    if "addizione"in ops :
        need_carry =random .random ()<cfg_map ["addizione"].get ("riporto",0 )/100
    need_borrow =None
    if "sottrazione"in ops :
        need_borrow =random .random ()<cfg_map ["sottrazione"].get ("prestito",0 )/100
    if reinforce_queue and random .random ()<0.4 :
        it =None
        try :
            it =reinforce_queue .popleft ()
        except IndexError :
            it =None
        if isinstance (it ,tuple )and len (it )==3 :
            a ,b ,c =it
            for op1 in ops :
                for op2 in ops :
                    b_owner =_mixed_owner (op1 ,op2 )
                    if _mixed3_ok (cfg_map ,need_carry ,need_borrow ,a ,op1 ,b ,op2 ,c ,_op_pool (cfg_map ,op1 ,"pool_a"),_op_pool (cfg_map ,b_owner ,"pool_b"),_op_pool (cfg_map ,op2 ,"pool_c")):
                        return a ,b ,c ,op1 ,op2 ,False,True
        if it is not None :
            reinforce_queue .appendleft (it )
    for _ in range (300 ):
        op1 =random .choice (ops )
        op2 =random .choice (ops )
        b_owner =_mixed_owner (op1 ,op2 )
        a_pool =_op_pool (cfg_map ,op1 ,"pool_a")
        b_pool =_op_pool (cfg_map ,b_owner ,"pool_b")
        c_pool =_op_pool (cfg_map ,op2 ,"pool_c")
        a =_choice (a_pool )
        b =_choice (b_pool )
        c =_choice (c_pool )
        if prev is not None and (a ,b ,c )==prev :
            continue
        if _mixed3_ok (cfg_map ,need_carry ,need_borrow ,a ,op1 ,b ,op2 ,c ,a_pool ,b_pool ,c_pool ):
            return a ,b ,c ,op1 ,op2 ,False,False
    op1 =random .choice (ops )
    op2 =random .choice (ops )
    b_owner =_mixed_owner (op1 ,op2 )
    a_pool =_op_pool (cfg_map ,op1 ,"pool_a")
    b_pool =_op_pool (cfg_map ,b_owner ,"pool_b")
    c_pool =_op_pool (cfg_map ,op2 ,"pool_c")
    a =random .choice (a_pool )if a_pool else 0
    b =1 if b_owner =="divisione"else (random .choice (b_pool )if b_pool else 0)
    c =1 if op2 =="divisione"else (random .choice (c_pool )if c_pool else 0)
    return a ,b ,c ,op1 ,op2 ,True,False


LEVELS ={}
for src in (data_path ,resource_path ):
    levels_path =src ("data/levels.json")
    if os .path .exists (levels_path ):
        data =load_json_file (levels_path )
        if isinstance (data ,dict ):
            normalized_levels ={}
            for raw_op ,entries in data .items ():
                op_key =legacy_operation_name (raw_op )
                if not isinstance (entries ,list ):
                    continue 
                normalized_levels [op_key ]=entries 
            LEVELS =normalized_levels 
            for op in LEVELS :
                if not isinstance (LEVELS [op ],list ):
                    continue 
                for lv in LEVELS [op ]:
                    lv ["pool_a"]=parse_pool (lv ["pool_a"])
                    lv ["pool_b"]=parse_pool (lv ["pool_b"])
                    lv .setdefault ("min_value",None )
                    lv .setdefault ("max_value",None )
        if LEVELS :
            break 
if not LEVELS :
    LEVELS ={"moltiplicazione":[],"addizione":[],"sottrazione":[],"divisione":[]}
default_level ={"pool_a":[0 ,1 ,2 ,3 ,4 ,5 ,6 ,7 ,8 ,9 ],"pool_b":[0 ,1 ,2 ,3 ,4 ,5 ,6 ,7 ,8 ,9 ]}
for op in ["moltiplicazione","addizione","sottrazione","divisione"]:
    if op not in LEVELS or not LEVELS [op ]:
        LEVELS [op ]=[default_level ]

STORY_ELEMENTS ={
    "moltiplicazione":"water",
    "addizione":"earth",
    "sottrazione":"wind",
    "divisione":"fire",
}

NUMPAD_DIGIT ={
pygame .K_KP0 :0 ,pygame .K_KP_0 :0 ,
pygame .K_KP1 :1 ,pygame .K_KP_1 :1 ,
pygame .K_KP2 :2 ,pygame .K_KP_2 :2 ,
pygame .K_KP3 :3 ,pygame .K_KP_3 :3 ,
pygame .K_KP4 :4 ,pygame .K_KP_4 :4 ,
pygame .K_KP5 :5 ,pygame .K_KP_5 :5 ,
pygame .K_KP6 :6 ,pygame .K_KP_6 :6 ,
pygame .K_KP7 :7 ,pygame .K_KP_7 :7 ,
pygame .K_KP8 :8 ,pygame .K_KP_8 :8 ,
pygame .K_KP9 :9 ,pygame .K_KP_9 :9 ,
}

def generate_operands (pool_a ,pool_b ,reinforce_queue ):
    if reinforce_queue and random .random ()<0.4 :
        a ,b =reinforce_queue .popleft ()
        return a ,b ,True
    return random .choice (pool_a ),random .choice (pool_b ),False

def generate_division_operands (pool_a ,pool_b ,reinforce_queue ,integer_result =True ):
    valid_b =[b for b in pool_b if b !=0 ]
    if not valid_b :
        return 1 ,1 ,False
    if integer_result :
        for _ in range (len (reinforce_queue )):
            a ,b =reinforce_queue .popleft ()
            if b !=0 and a >0 and a %b ==0 :
                return a ,b ,True
            reinforce_queue .append ((a ,b ))
        for _ in range (50 ):
            b =random .choice (valid_b )
            valid_a =[a for a in pool_a if a >0 and a %b ==0 ]
            if valid_a :
                return random .choice (valid_a ),b ,False
        b =random .choice (valid_b )
        return b ,b ,False

    for _ in range (len (reinforce_queue )):
        a ,b =reinforce_queue .popleft ()
        if b !=0 and finite_decimal_places (a ,b )is not None :
            return a ,b ,True
        reinforce_queue .append ((a ,b ))

    for _ in range (100 ):
        b =random .choice (valid_b )
        a =random .choice (pool_a )
        if finite_decimal_places (a ,b )is not None :
            if a %b !=0 or pool_b .count (b )==1 :
                return a ,b ,False
    for _ in range (50 ):
        b =random .choice (valid_b )
        a =random .choice (pool_a )
        if finite_decimal_places (a ,b )is not None :
            return a ,b ,False
    return random .choice (pool_a ),random .choice (valid_b ),False

class Game :
    def __init__ (self ):
        pygame .init ()
        self .fullscreen =True 
        self .window_mode ="1920x1080" 
        try :
            icon =pygame .image .load (resource_path ("graphics/misc/icon.png"))
            if not (icon .get_flags ()&pygame .SRCALPHA ):
                icon =icon .convert_alpha ()
            pygame .display .set_icon (icon )
        except (pygame .error ,OSError ):
            pass 
        try :
            self ._display =pygame .display .set_mode ((0 ,0 ),pygame .FULLSCREEN )
        except pygame .error :
            log_critical ("Fullscreen non disponibile, avvio in finestra:\n"+"".join (traceback .format_exc ()))
            self .fullscreen =False
            self ._display =pygame .display .set_mode ((1920 ,1080 ))
        self ._monitor_w ,self ._monitor_h =self ._display .get_size ()
        self .screen =self ._make_canvas ()
        self ._overlay =pygame .Surface ((CANVAS_WIDTH ,CANVAS_HEIGHT ))
        pygame .display .set_caption ("Math Wizard")
        self ._update_fit ()
        self .setup_cursor ()
        self .clock =pygame .time .Clock ()
        self .running =True 
        self ._text_cache ={}
        self ._scaled =None 
        self ._glow_cache ={}
        self ._last_update_ms =pygame .time .get_ticks ()
        self ._dt =1.0 /FPS 
        self .story_typing_accum =0.0 
        self ._tooltip_panels ={}
        self .tooltip_items =[]
        self .tooltip_key =None
        self .tooltip_since =0
        self .tooltip_state =None
        self .state =GAME_STATE_SPLASH
        self .splash_start =pygame .time .get_ticks ()
        self .splash_skip =False 
        self .player_exit_retry =False 
        self .player_exit_reset_timeout =False 
        self .return_to_game =False 
        self .character_entry =False 
        self .character_entry_start =0 
        self .character_entry_x =0 
        self .player_in_dir ="sx"
        self .player_out_dir ="dx"
        self .player_entrance =True 
        self .monster_in_dir ="dx"
        self .player_flip =False 
        self .player_stand_x =112 
        self .monster_type ="walk"
        self .monster_y_offset =0 
        self .debug =False 
        self .debug_buf =""
        self .integer_result =True
        self .scene_phase =None 
        self .scene_data =None 
        self .scene_npcs =[]
        self .scene_start =0 
        self .scene_exit_start =0 
        self .scene_dialogue_idx =0 
        self .scene_dialogue_start =0 
        self .scene_on_complete =None 
        self .level_scene_before =None 
        self .level_scene_after =None 

        self .font_title =pygame .font .Font (resource_path (FONT_PATH ),120 )
        self .font_large =pygame .font .Font (resource_path (FONT_PATH ),72 )
        self .font_medium =pygame .font .Font (resource_path (FONT_PATH ),48 )
        self .story_font =pygame .font .Font (resource_path (FONT_PATH ),54 )
        self .font_small =pygame .font .Font (resource_path (FONT_PATH ),36 )
        self .font_input =pygame .font .Font (resource_path (FONT_PATH ),66 )
        self .font_debug =pygame .font .Font (None ,22 )
        self .font_num =pygame .font .Font (resource_path (FONT_PATH ),42 )
        self .font_tiny =pygame .font .Font (resource_path (FONT_PATH ),26 )
        self .font_log =pygame .font .Font (resource_path (FONT_PATH ),SESSION_LOG_FONT_SIZE )

        self .load_resources ()
        self .setup_profiles ()
        self .music_loaded =False 
        self .music_files ={}
        for name in ("background",):
            mp3_path =resource_path (os .path .join ("music",name +".mp3"))
            if os .path .exists (mp3_path ):
                self .music_files [name ]=mp3_path 
        self .level_tracks =[]
        for i in range (4 ):
            mp3_path =resource_path (os .path .join ("music",f"level{i}.mp3"))
            if os .path .exists (mp3_path ):
                self .level_tracks .append (mp3_path )
        self .music_files ["level"]=""
        self ._last_level_track_idx =-1 
        if "background"in self .music_files :
            try :
                pygame .mixer .music .load (self .music_files ["background"])
                self .music_loaded =True
            except pygame .error :
                pass 
        self .reset_game_state ()
        self .update_available =False 
        self .update_link_rect =None 
        self .current_music ="background"
        self ._music_start_tick =0
        self .music_crossfade_target =None
        self .music_crossfade_start =0
        self .music_crossfade_dur =500
        self .sfx_volume =50 
        self .sfx ={}
        for name in ("zap","hit"):
            sfx_path =resource_path (os .path .join ("music",name +".mp3"))
            if os .path .exists (sfx_path ):
                try :
                    self .sfx [name ]=pygame .mixer .Sound (sfx_path )
                except pygame .error :
                    pass 
        threading .Thread (target =self .check_for_update ,daemon =True ).start ()

    def switch_music (self ,target ):
        if target =="level":
            if not self .level_tracks :
                return 
            if len (self .level_tracks )==1 :
                idx =0
            else :
                candidates =[i for i in range (len (self .level_tracks ))if i !=self ._last_level_track_idx ]
                idx =random .choice (candidates )
            self ._last_level_track_idx =idx
            self .music_files ["level"]=self .level_tracks [idx]
            self .music_crossfade_target ="level"
            self .music_crossfade_start =pygame .time .get_ticks ()
            return 
        if target not in self .music_files or target ==self .current_music :
            return 
        self .music_crossfade_target =target
        self .music_crossfade_start =pygame .time .get_ticks ()

    def play_sfx (self ,name ):
        snd =self .sfx .get (name )
        if snd :
            snd .set_volume (self .sfx_volume /100 )
            snd .play ()

    def _apply_hold_action (self ,action ):
        if action =="mus_minus":
            self .music_volume =max (0 ,self .music_volume -5 )
            pygame .mixer .music .set_volume (self .music_volume /100 )
            self .save_profile_config ()
        elif action =="mus_plus":
            self .music_volume =min (100 ,self .music_volume +5 )
            pygame .mixer .music .set_volume (self .music_volume /100 )
            self .save_profile_config ()
        elif action =="sfx_minus":
            self .sfx_volume =max (0 ,self .sfx_volume -5 )
            self .save_profile_config ()
        elif action =="sfx_plus":
            self .sfx_volume =min (100 ,self .sfx_volume +5 )
            self .save_profile_config ()
        elif action =="auto_timeout_minus":
            self .auto_timeout =max (3 ,self .auto_timeout -1 )
            self .save_profile_config ()
        elif action =="auto_timeout_plus":
            self .auto_timeout =min (99 ,self .auto_timeout +1 )
            self .save_profile_config ()
        elif action =="initial_level_minus":
            self .set_initial_level (self .initial_level -1 )
            self .save_profile_config ()
        elif action =="initial_level_plus":
            self .set_initial_level (self .initial_level +1 )
            self .save_profile_config ()
        elif action =="risultato_minimo_minus":
            self .config ["risultato_minimo"]=max (-99 ,self .config ["risultato_minimo"]-1 )
            self .save_profile_config ()
        elif action =="risultato_minimo_plus":
            self .config ["risultato_minimo"]=min (199 ,self .config ["risultato_minimo"]+1 )
            self .save_profile_config ()
        elif action =="risultato_massimo_minus":
            self .config ["risultato_massimo"]=max (0 ,self .config ["risultato_massimo"]-1 )
            self .save_profile_config ()
        elif action =="risultato_massimo_plus":
            self .config ["risultato_massimo"]=min (199 ,self .config ["risultato_massimo"]+1 )
            self .save_profile_config ()
        elif action =="riporto_minus":
            self .config ["riporto"]=max (0 ,self .config ["riporto"]-5 )
            self .save_profile_config ()
        elif action =="riporto_plus":
            self .config ["riporto"]=min (100 ,self .config ["riporto"]+5 )
            self .save_profile_config ()
        elif action =="prestito_minus":
            self .config ["prestito"]=max (0 ,self .config ["prestito"]-5 )
            self .save_profile_config ()
        elif action =="prestito_plus":
            self .config ["prestito"]=min (100 ,self .config ["prestito"]+5 )
            self .save_profile_config ()
        elif action =="domande_minus":
            self .config ["domande"]=max (1 ,self .config ["domande"]-1 )
            self .save_profile_config ()
        elif action =="domande_plus":
            self .config ["domande"]=min (99 ,self .config ["domande"]+1 )
            self .save_profile_config ()
        elif action =="timeout_minus":
            self .config ["timeout"]=max (3 ,self .config ["timeout"]-1 )
            self .save_profile_config ()
        elif action =="timeout_plus":
            self .config ["timeout"]=min (99 ,self .config ["timeout"]+1 )
            self .save_profile_config ()

    def setup_cursor (self ):
        try :
            import os 
            path =resource_path (os .path .join ("graphics","misc","mouse.cur"))
            if not os .path .exists (path ):
                return 
            surf =pygame .image .load (path )
            if not (surf .get_flags ()&pygame .SRCALPHA ):
                surf =surf .convert_alpha ()
            surf =pygame .transform .scale_by (surf ,1 )
            cursor =pygame .cursors .Cursor ((0 ,0 ),surf )
            pygame .mouse .set_cursor (cursor )
        except (pygame .error ,OSError )as e :
            print (f"Warning: unable to set custom cursor from mouse.cur: {e }")

    def update_char_image (self ):
        data =self .char_data .get (self .config_gender ,self .char_data ["F"])
        self .char_img =data ["idle"][0 ]
        self .char_w ,self .char_h =self .char_img .get_size ()

    def load_resources (self ):
        self .bg =safe_load_image (resource_path ("graphics/backgrounds/village.png"),(CANVAS_WIDTH ,CANVAS_HEIGHT ),convert_alpha =False )
        self .bg_menu =safe_load_image (resource_path ("graphics/misc/background_menu.png"),(CANVAS_WIDTH ,CANVAS_HEIGHT ),convert_alpha =False )
        self .bg_options =safe_load_image (resource_path ("graphics/misc/background_options.png"),(CANVAS_WIDTH ,CANVAS_HEIGHT ),convert_alpha =False )

        self .backgrounds ={"village":self .bg }
        self ._bg_files ={}
        self ._bg_names =[]
        bg_dir =resource_path ("graphics/backgrounds")
        if os .path .isdir (bg_dir ):
            for fname in sorted (os .listdir (bg_dir )):
                if fname .lower ().endswith ((".png",".jpg",".bmp")):
                    stem =os .path .splitext (fname )[0 ]
                    self ._bg_files [stem ]=os .path .join (bg_dir ,fname )
                    self ._bg_names .append (stem )
        self .game_bg =self .bg 
        self .story_next_bg =self .bg 

        pw ,ph =900 ,1330 
        target_w =160 
        self .char_data ={}
        for key ,path in [("F",resource_path ("graphics/players/playerf.png")),("M",resource_path ("graphics/players/playerm.png"))]:
            idle_frames =self .load_spritesheet (path ,160 ,1 ,row =1 ,rows =2 ,cols =4 ,frame_offset =0 ,flip_x =False ,scale =False ,out_size =(410 ,440 ))
            frame0 =idle_frames [0 ].copy ()
            frame1 =pygame .transform .scale (frame0 ,(frame0 .get_width (),frame0 .get_height ()-2 ))
            self .idle_h =frame0 .get_height ()
            idle_frames =[frame0 ,frame1 ]
            shake_frame =self .load_spritesheet (path ,160 ,1 ,row =1 ,rows =2 ,cols =4 ,frame_offset =1 ,flip_x =False ,scale =False ,out_size =(410 ,440 ))[0 ]
            profile_img =self .load_spritesheet (path ,160 ,1 ,row =1 ,rows =2 ,cols =4 ,frame_offset =0 ,flip_x =False ,scale =False ,out_size =(410 ,440 ))[0 ]
            hit_frame =self .load_spritesheet (path ,160 ,1 ,row =1 ,rows =2 ,cols =4 ,frame_offset =3 ,flip_x =False ,scale =False ,out_size =(410 ,440 ))[0 ]
            charge_frame =self .load_spritesheet (path ,160 ,1 ,row =1 ,rows =2 ,cols =4 ,frame_offset =2 ,flip_x =False ,scale =False ,out_size =(410 ,440 ))[0 ]
            self .char_data [key ]={"idle":idle_frames ,"profile":profile_img ,"hit":hit_frame ,"charge":charge_frame ,"shake":shake_frame }
            run_frames =self .load_spritesheet (path ,160 ,4 ,row =0 ,rows =2 ,cols =4 ,frame_offset =0 ,flip_x =False ,scale =False ,out_size =(410 ,440 ))
            self .char_data [key ]["run"]=run_frames 
        self .char_img =self .char_data ["F"]["idle"][0 ]
        self .char_h =self .char_img .get_height ()
        self .char_anim_timer =0 
        self .char_anim_frame =0 

        self .monsters ={}
        placeholder_frame =make_placeholder_surface ((100 ,100 ))
        self .monster_frames =[placeholder_frame ]
        self .monster_hit_img =placeholder_frame 
        self .monster_img =placeholder_frame 
        self .monster_anim_speed =150 
        self .monster_hit_delay =150 
        self .previous_monster =None 

        self .boss_data =None 
        self .boss_element ="water" 

        self .heart_red =safe_load_image (resource_path ("graphics/misc/lives.png"),(53 ,53 ))
        self .heart_grey =safe_load_image (resource_path ("graphics/misc/lives_lost.png"),(53 ,53 ))

        self .logo =safe_load_image (resource_path ("graphics/misc/logo.png"),(CANVAS_WIDTH ,CANVAS_HEIGHT ))
        self .gear_img =safe_load_image (resource_path ("graphics/misc/gear.png"),(66 ,66 ))

        self .git_icon =scale_to_fit (safe_load_image (resource_path ("graphics/misc/git.png"),None ),(45 ,45 ))
        self .kofi_icon =scale_to_fit (safe_load_image (resource_path ("graphics/misc/kofi.png"),None ),(45 ,45 ))

    def load_spritesheet (self ,path ,target_w ,frame_count ,row =0 ,rows =1 ,cols =None ,frame_offset =0 ,flip_x =True ,scale =True ,out_size =None ):
        try :
            sheet =pygame .image .load (path ).convert_alpha ()
        except (pygame .error ,OSError )as e :
            print (f"Warning: unable to load sprite sheet '{path }': {e }")
            placeholder =make_placeholder_surface ((target_w ,target_w ))
            return [placeholder ]*frame_count 
        if flip_x :
            sheet =pygame .transform .flip (sheet ,True ,False )
        ncols =cols if cols is not None else frame_count 
        fw =sheet .get_width ()//ncols 
        fh =sheet .get_height ()//rows 
        if fw <=0 or fh <=0 :
            placeholder =make_placeholder_surface ((target_w ,target_w ))
            return [placeholder ]*frame_count 
        frames =[]
        for i in range (frame_count ):
            frame =sheet .subsurface (((i +frame_offset )*fw ,row *fh ,fw ,fh ))
            if out_size :
                frames .append (pygame .transform .scale (frame ,out_size ))
            elif scale :
                frames .append (pygame .transform .scale (frame ,(target_w ,int (target_w /fw *fh ))))
            else :
                frames .append (frame )
        return frames 

    def _get_bg (self ,name ):
        if not name :
            return self .bg 
        surf =self .backgrounds .get (name )
        if surf is None :
            path =self ._bg_files .get (name )
            if path :
                surf =safe_load_image (path ,(CANVAS_WIDTH ,CANVAS_HEIGHT ),convert_alpha =False )
                self .backgrounds [name ]=surf 
        return surf 

    def _get_boss_data (self ):
        element =STORY_ELEMENTS .get (self .config_story_operation ,"water")
        if self .boss_data is not None and self .boss_element ==element :
            return self .boss_data 
        boss_path =resource_path ("graphics/monsters/monster_%s.png"%element )
        if os .path .exists (boss_path ):
            boss_walk =self .load_spritesheet (boss_path ,585 ,2 ,row =0 ,rows =2 ,cols =2 ,frame_offset =0 ,flip_x =False )
            boss_hit =self .load_spritesheet (boss_path ,585 ,1 ,row =1 ,rows =2 ,cols =2 ,frame_offset =0 ,flip_x =False )[0 ]
            boss_defeated =self .load_spritesheet (boss_path ,585 ,1 ,row =1 ,rows =2 ,cols =2 ,frame_offset =1 ,flip_x =False )[0 ]
            self .boss_data ={"walk":boss_walk ,"hit":boss_hit ,"defeated":boss_defeated }
            self .boss_element =element 
        return self .boss_data 

    def _get_monster (self ,idx ):
        monster =self .monsters .get (idx )
        if monster is not None :
            return monster 
        path =resource_path ("graphics/monsters/monster%d.png"%idx )
        if os .path .exists (path ):
            frames =self .load_spritesheet (path ,300 ,4 ,row =0 ,rows =2 ,cols =4 )
            hit =self .load_spritesheet (path ,300 ,1 ,row =1 ,rows =2 ,cols =4 ,frame_offset =3 )[0 ]
            monster ={"frames":frames ,"hit":hit ,"idx":idx }
        else :
            placeholder =make_placeholder_surface ((100 ,100 ))
            monster ={"frames":[placeholder ],"hit":placeholder ,"idx":idx }
        self .monsters [idx ]=monster 
        return monster 

    def _ensure_monsters (self ,wanted ):
        keep =set (wanted )
        for idx in list (self .monsters .keys ()):
            if idx not in keep :
                del self .monsters [idx ]
        for idx in wanted :
            self ._get_monster (idx )

    def _prune_backgrounds (self ):
        keep ={id (self .bg ),id (self .bg_menu ),id (self .bg_options ),id (self .game_bg ),id (self .story_next_bg )}
        for name in list (self .backgrounds .keys ()):
            if id (self .backgrounds [name ])not in keep :
                del self .backgrounds [name ]

    def compute_windowed_size (self ):
        try :
            sizes =pygame .display .get_desktop_sizes ()
        except (pygame .error ,AttributeError ):
            sizes =[]
        if not sizes :
            return (CANVAS_WIDTH ,CANVAS_HEIGHT )
        dw ,dh =sizes [0 ]
        mw ,mh =int (dw *0.95 ),int (dh *0.95 )
        w =max (640 ,mw )
        h =int (w *CANVAS_HEIGHT /CANVAS_WIDTH )
        if h >mh :
            h =max (480 ,mh )
            w =int (h *CANVAS_WIDTH /CANVAS_HEIGHT )
        return (w ,h )

    @staticmethod
    def _make_canvas ():
        surf =pygame .Surface ((CANVAS_WIDTH ,CANVAS_HEIGHT ))
        if surf .get_masks ()[3 ]!=0 :
            try :
                surf =pygame .Surface ((CANVAS_WIDTH ,CANVAS_HEIGHT ),0 ,24 )
            except (pygame .error ,ValueError ):
                pass 
        return surf

    def _enter_fullscreen (self ):
        self .fullscreen =True 
        self ._apply_display_mode ()

    def _apply_display_mode (self ):
        if self .fullscreen :
            try :
                self ._display =pygame .display .set_mode ((0 ,0 ),pygame .FULLSCREEN )
            except pygame .error :
                log_critical ("Fullscreen non disponibile, avvio in finestra:\n"+"".join (traceback .format_exc ()))
                self .fullscreen =False
                self ._display =pygame .display .set_mode ((1920 ,1080 ))
            self ._monitor_w ,self ._monitor_h =self ._display .get_size ()
        else :
            w ,h =WINDOWED_SIZES .get (self .window_mode ,(CANVAS_WIDTH ,CANVAS_HEIGHT ))
            self ._display =pygame .display .set_mode ((w ,h ))
            self ._monitor_w ,self ._monitor_h =self ._display .get_size ()
        self .screen =self ._make_canvas ()
        self ._overlay =pygame .Surface ((CANVAS_WIDTH ,CANVAS_HEIGHT ))
        self ._scaled =None 
        self ._update_fit ()

    def _cycle_display_mode (self ,full_cycle ):
        if self .fullscreen :
            return (False ,"1920x1080"if full_cycle else self .window_mode )
        if not full_cycle :
            return (True ,self .window_mode )
        if self .window_mode =="1280x720" :
            return (True ,self .window_mode )
        return (False ,"1280x720")

    def _resize_display (self ,size ):
        if not size or len (size )!=2 :
            return 
        target_w ,target_h =int (size [0 ]),int (size [1 ])
        self ._display =pygame .display .set_mode ((target_w ,target_h ))
        self ._monitor_w ,self ._monitor_h =self ._display .get_size ()
        self .screen =self ._make_canvas ()
        self ._overlay =pygame .Surface ((CANVAS_WIDTH ,CANVAS_HEIGHT ))
        self ._scaled =None 
        self ._update_fit ()

    def _reconvert_alpha_surfaces (self ):
        for attr in ("bg","bg_menu","bg_options","game_bg","story_next_bg"):
            surf =getattr (self ,attr ,None )
            if isinstance (surf ,pygame .Surface ):
                setattr (self ,attr ,surf .convert_alpha ())
        for key ,surf in list (self .backgrounds .items ()):
            if isinstance (surf ,pygame .Surface ):
                self .backgrounds [key ]=surf .convert_alpha ()

    def _update_fit (self ):
        dw ,dh =self ._display .get_size ()
        scale =min (dw /CANVAS_WIDTH ,dh /CANVAS_HEIGHT )
        cw =int (CANVAS_WIDTH *scale )
        ch =int (CANVAS_HEIGHT *scale )
        self ._fit_x =(dw -cw )//2 
        self ._fit_y =(dh -ch )//2 
        self ._fit_w =cw 
        self ._fit_h =ch 
        self ._fit_scale =scale 

    def _fit_rect (self ):
        return self ._fit_x ,self ._fit_y ,self ._fit_w ,self ._fit_h ,0 ,0 

    def _scale_to_canvas (self ,x ,y ):
        x =int ((x -self ._fit_x )/self ._fit_scale )
        y =int ((y -self ._fit_y )/self ._fit_scale )
        x =max (0 ,min (x ,CANVAS_WIDTH -1 ))
        y =max (0 ,min (y ,CANVAS_HEIGHT -1 ))
        return x ,y 

    def _mouse_pos (self ):
        mx ,my =pygame .mouse .get_pos ()
        return self ._scale_to_canvas (mx ,my )

    def set_state (self ,state ,reset_scene =False ):
        self .state =normalize_game_state (state )
        if reset_scene :
            self .scene_phase =None 
            self .scene_data =None 
            self .scene_npcs =[]
            self .scene_on_complete =None 

    def set_scene_phase (self ,phase ,reset_dialogue =False ):
        self .scene_phase =normalize_scene_phase (phase )
        if reset_dialogue :
            self .scene_dialogue_idx =0 
            self .scene_dialogue_start =0 

    def setup_profiles (self ):
        os .makedirs (PROFILES_DIR ,exist_ok =True )
        idx_file =os .path .join (PROFILES_DIR ,"profiles.json")
        self .profile_cursor =0 
        self .profile_input =""
        self .profile_input_mode =False 
        self .profile_gender_mode =False 
        self .new_profile_name =""
        self .config_cursor_row =0 
        self .config_cursor_col =0 
        self .config_cursor_subrow =0 
        self .reset_profile_config ()
        self .wrong_questions =[]

        self .story_entries =[]
        for src in (data_path ,resource_path ):
            story_path =src ("data/story.json")
            if os .path .exists (story_path ):
                data =load_json_file (story_path )
                if isinstance (data ,list ):
                    self .story_entries =data 
                if self .story_entries :
                    break 
        self .story_idx =0 
        self .num_story_levels =sum (1 for e in self .story_entries if normalize_story_entry (e ) .get ("type")=="level")

        self .version ="1.5.22"

        self .profiles =[]
        self .current_profile =""
        data =load_json_file (idx_file )
        if isinstance (data ,dict ):
            profiles =[]
            for p in data .get ("profiles",[]):
                p =sanitize_profile_name (p )
                if p and os .path .isdir (os .path .join (PROFILES_DIR ,p )):
                    profiles .append (p )
            self .profiles =list (dict .fromkeys (profiles ))
            current =sanitize_profile_name (data .get ("current",""))
            self .current_profile =current if current in self .profiles else ""
        self .ensure_profile_configs ()
        if self .current_profile in self .profiles :
            self .load_profile_config (self .current_profile )
            self .update_char_image ()

    def reset_profile_config (self ):
        self .config_gender ="F"
        self .config_story_operation ="moltiplicazione"
        self .config_operation ="moltiplicazione"
        self .config_by_operation ={}
        self .config_by_operation ["moltiplicazione"]={
        "pool_a":[n <10 for n in range (20 )],
        "pool_b":[n <10 for n in range (20 )],
        "pool_c":[n <10 for n in range (20 )],
        "domande":10 ,
        "swap":True ,
        "timeout":15 ,
        }
        for op in ["addizione","sottrazione","divisione"]:
            self .config_by_operation [op ]={
            "pool_a":[n <100 for n in range (200 )],
            "pool_b":[n <100 for n in range (200 )],
            "pool_c":[n <100 for n in range (200 )],
            "domande":10 ,
            "swap":True ,
            "timeout":15 ,
            }
        self .config_by_operation ["addizione"]["riporto"]=50
        self .config_by_operation ["sottrazione"]["prestito"]=50 
        self .config_by_operation ["divisione"]["risultato_intero"]=True 
        self .config_by_operation ["divisione"]["swap"]=False 
        for op in ["moltiplicazione","addizione","sottrazione","divisione"]:
            self .config_by_operation[op]["risultato_minimo"] = 0
            self .config_by_operation[op]["risultato_massimo"] = 100
        self .config =self .config_by_operation [self .config_operation ]
        self .auto_timeout =15 
        self .story_timeout_reduction =True 
        self .initial_level =1 
        self .initial_level_by_op ={"moltiplicazione":1 ,"addizione":1 ,"sottrazione":1 ,"divisione":1 }
        self .difficulty_position_by_op ={"moltiplicazione":0 ,"addizione":0 ,"sottrazione":0 ,"divisione":6 }
        self .difficulty_position =0
        self .dragging_difficulty =False
        self .story_progress ={"moltiplicazione":0 ,"addizione":0 ,"sottrazione":0 ,"divisione":0 }
        self .story_completed ={"moltiplicazione":False ,"addizione":False ,"sottrazione":False ,"divisione":False }
        self .plus_unlocked =False
        self .config_plus_missing_operand =False
        self .config_plus_three_operands =False
        self .config_plus_mixed_operations =False
        self .config_plus_inequalities =False
        self .config_plus_mixed_ops ={"moltiplicazione":False ,"addizione":False ,"sottrazione":False ,"divisione":False }
        self .music_volume =20 
        self .sfx_volume =50 
        self .profile_uuid =new_profile_uuid ()

    def save_profiles (self ):
        path =os .path .join (PROFILES_DIR ,"profiles.json")
        save_json_file (path ,{"profiles":self .profiles ,"current":self .current_profile })

    def delete_current_profile (self ):
        nome =sanitize_profile_name (self .current_profile )
        if not nome or nome not in self .profiles :
            self .state =GAME_STATE_OPTIONS
            return 
        prof_dir =os .path .join (PROFILES_DIR ,nome )
        if os .path .isdir (prof_dir ):
            shutil .rmtree (prof_dir )
        self .profiles .remove (nome )
        getattr (self ,"_profile_gender_cache",{}).pop (nome ,None )
        self .current_profile =""
        self .profile_cursor =0 
        self .save_profiles ()
        self .state =GAME_STATE_PROFILE_SELECT

    def check_for_update (self ):
        try :
            req =urllib .request .Request ("https://api.github.com/repos/thefactor82/math-wizard/releases/latest",headers ={"User-Agent":"MathWizard"})
            data =self ._fetch_release (req )
            latest =parse_version (data .get ("tag_name","")or data .get ("name",""))
            current =parse_version (self .version )
            if latest and current and latest >current :
                self .update_available =True 
        except Exception as e :
            print (f"MW update check failed: {e }")

    def _fetch_release (self ,req ):
        try :
            import certifi 
            ctx =ssl .create_default_context (cafile =certifi .where ())
            with urllib .request .urlopen (req ,context =ctx ,timeout =10 )as resp :
                return json .loads (resp .read ().decode ("utf-8"))
        except ImportError :
            pass 
        try :
            with urllib .request .urlopen (req ,timeout =10 )as resp :
                return json .loads (resp .read ().decode ("utf-8"))
        except Exception :
            ctx =ssl ._create_unverified_context ()
            with urllib .request .urlopen (req ,context =ctx ,timeout =10 )as resp :
                return json .loads (resp .read ().decode ("utf-8")) 

    def profile_config_data (self ):
        data ={
        "gender":self .config_gender ,
        "story_operation":normalize_operation_name (self .config_story_operation ),
        "auto_timeout":self .auto_timeout ,
        "story_timeout_reduction":bool (self .story_timeout_reduction ),
        "initial_level":self .initial_level ,
        "initial_level_by_op":{normalize_operation_name (k ):int (v )for k ,v in self .initial_level_by_op .items ()},
        "difficulty_position":self .difficulty_position ,
        "difficulty_position_by_op":{normalize_operation_name (k ):int (v )for k ,v in self .difficulty_position_by_op .items ()},
        "story_progress":{normalize_operation_name (k ):int (v )for k ,v in self .story_progress .items ()},
        "story_completed":{normalize_operation_name (k ):bool (v )for k ,v in self .story_completed .items ()},
        "plus_unlocked":bool (self .plus_unlocked ),
        "plus_missing_operand":bool (self .config_plus_missing_operand ),
        "plus_three_operands":bool (self .config_plus_three_operands ),
        "plus_mixed_operations":bool (self .config_plus_mixed_operations ),
        "plus_inequalities":bool (self .config_plus_inequalities ),
        "plus_mixed_ops":{normalize_operation_name (k ):bool (v )for k ,v in self .config_plus_mixed_ops .items ()},
        "fullscreen":self .fullscreen ,
        "window_mode":self .window_mode ,
        "music_volume":self .music_volume ,
        "effects_volume":self .sfx_volume ,
        "uuid":self .profile_uuid ,
        }
        for op in ["moltiplicazione","addizione","sottrazione","divisione"]:
            canonical =normalize_operation_name (op )
            data [canonical ]=dict (self .config_by_operation [op ])
        return data

    def save_profile_config (self ,nome =None ):
        nome =nome or self .current_profile 
        nome =sanitize_profile_name (nome )
        if not nome :
            return 
        prof_dir =os .path .join (PROFILES_DIR ,nome )
        os .makedirs (prof_dir ,exist_ok =True )
        path =os .path .join (prof_dir ,"config.json")
        save_json_file (path ,self .profile_config_data ())
        getattr (self ,"_profile_gender_cache",{}).pop (nome ,None )

    def ensure_profile_configs (self ):
        legacy_top ={
        "genere":"gender",
        "storia_operazione":"story_operation",
        "storia_progresso":"story_progress",
        "storia_completata":"story_completed",
        "difficolta_posizione_per_op":"difficulty_position_by_op",
        "livello_iniziale_per_op":"initial_level_by_op",
        "difficolta_posizione":"difficulty_position",
        "livello_iniziale":"initial_level",
        "plus_operando_mancante":"plus_missing_operand",
        "plus_tre_operandi":"plus_three_operands",
        }
        by_op_keys =["story_progress","story_completed","initial_level_by_op","difficulty_position_by_op"]
        try :
            names =[nome for nome in os .listdir (PROFILES_DIR )
                    if os .path .isdir (os .path .join (PROFILES_DIR ,nome ))
                    and not nome .startswith (".")
                    and sanitize_profile_name (nome )==nome ]
        except OSError :
            names =[]
        for nome in sorted (names ):
            try :
                path =os .path .join (PROFILES_DIR ,nome ,"config.json")
                base =load_json_file (path )
                if not isinstance (base ,dict ):
                    base ={}
                normed ={}
                for k ,v in base .items ():
                    if not isinstance (k ,str ):
                        continue 
                    if k in legacy_top :
                        k =legacy_top [k ]
                    if normalize_operation_name (k )!=k :
                        normed [normalize_operation_name (k )]=v
                        continue 
                    if isinstance (v ,dict )and k in by_op_keys :
                        normed [k ]={normalize_operation_name (ik ):iv for ik ,iv in v .items ()}
                    elif k =="story_operation"and v is not None :
                        normed [k ]=normalize_operation_name (v )
                    else :
                        normed [k ]=v
                for op in operation_key_list ():
                    if isinstance (normed .get (op ),dict ):
                        normed [op ]={k :v for k ,v in normed [op ].items ()if k !="somma_massima"}
                self .reset_profile_config ()
                candidate =self .profile_config_data ()
                merged =dict (normed )
                for k ,cand_v in candidate .items ():
                    if isinstance (cand_v ,dict )and isinstance (merged .get (k ),dict ):
                        out =dict (merged [k ])
                        if "pool_b"in out and "pool_c"not in out :
                            out ["pool_c"]=list (out ["pool_b"])
                        for ik ,iv in cand_v .items ():
                            out .setdefault (ik ,iv )
                        merged [k ]=out
                    elif k not in merged :
                        merged [k ]=cand_v
                if merged !=base :
                    save_json_file (path ,merged )
                    print (f"Profile '{nome}' aligned")
            except Exception as e :
                print (f"Warning: unable to align profile '{nome}': {e }")

    def load_profile_config (self ,nome ):
        nome =sanitize_profile_name (nome )
        if not nome :
            return 
        path =os .path .join (PROFILES_DIR ,nome ,"config.json")
        if not os .path .exists (path ):
            return 
        data =load_json_file (path )
        if not isinstance (data ,dict ):
            return 
        if any (key in data for key in ["moltiplicazione","addizione","sottrazione","divisione","multiplication","addition","subtraction","division"]):
            for op in ["moltiplicazione","addizione","sottrazione","divisione"]:
                candidates =[]
                for key in [normalize_operation_name (op ),op ]:
                    if key in data and isinstance (data [key ],dict ):
                        candidates .append (key )
                if not candidates :
                    continue 
                raw =data [candidates [0 ]]
                pool_len =20 if op =="moltiplicazione"else 200
                if "pool_a"in raw :
                    self .config_by_operation [op ]["pool_a"]=normalize_pool_list (raw ["pool_a"],pool_len )
                if "pool_b"in raw :
                    self .config_by_operation [op ]["pool_b"]=normalize_pool_list (raw ["pool_b"],pool_len )
                if "pool_c"in raw :
                    self .config_by_operation [op ]["pool_c"]=normalize_pool_list (raw ["pool_c"],pool_len )
                else :
                    self .config_by_operation [op ]["pool_c"]=list (self .config_by_operation [op ]["pool_b"])
                self .config_by_operation [op ].update ({k :v for k ,v in raw .items ()if k not in ("pool_a","pool_b","pool_c","somma_massima")})
            self .config_gender =data .get ("gender",data .get ("genere",self .config_gender ))
            self .config_story_operation =legacy_operation_name (data .get ("story_operation",data .get ("storia_operazione",self .config_story_operation )))
            self .auto_timeout =data .get ("auto_timeout",self .auto_timeout )
            il_by_op =data .get ("initial_level_by_op",data .get ("livello_iniziale_per_op",None ))
            flat_il =data .get ("initial_level",data .get ("livello_iniziale",None ))
            if isinstance (il_by_op ,dict ):
                for op ,val in il_by_op .items ():
                    if isinstance (val ,(int ,float )):
                        self .initial_level_by_op [legacy_operation_name (op )]=int (val )
            elif flat_il is not None :
                for op in self .initial_level_by_op :
                    self .initial_level_by_op [op ]=int (flat_il )
            dp_by_op =data .get ("difficulty_position_by_op",data .get ("difficolta_posizione_per_op",None ))
            if isinstance (dp_by_op ,dict ):
                self .difficulty_position_by_op .update ({legacy_operation_name (k ):v for k ,v in dp_by_op .items ()})
            else :
                self .difficulty_position_by_op [self .config_story_operation ]=data .get ("difficulty_position",data .get ("difficolta_posizione",self .difficulty_position ))
            self .restore_difficulty_position ()
            story_progress =data .get ("story_progress",data .get ("storia_progresso",self .story_progress ))
            if isinstance (story_progress ,dict ):
                for op ,val in story_progress .items ():
                    if isinstance (val ,(int ,float )):
                        self .story_progress [legacy_operation_name (op )]=int (val )
            story_completed =data .get ("story_completed",data .get ("storia_completata",self .story_completed ))
            if isinstance (story_completed ,dict ):
                self .story_completed .update ({legacy_operation_name (k ):v for k ,v in story_completed .items ()})
            for op in self .story_completed :
                if not self .story_completed [op ]and self .story_progress .get (op ,0 )>=self .num_story_levels :
                    self .story_completed [op ]=True 
            self .plus_unlocked =bool (data .get ("plus_unlocked",False ))
            saved_uuid =data .get ("uuid")
            if isinstance (saved_uuid ,str )and saved_uuid .strip ():
                self .profile_uuid =saved_uuid .strip ()
            self .config_plus_missing_operand =bool (data .get ("plus_missing_operand",data .get ("plus_operando_mancante",False )))
            self .config_plus_three_operands =bool (data .get ("plus_three_operands",data .get ("plus_tre_operandi",False )))
            self .config_plus_mixed_operations =bool (data .get ("plus_mixed_operations",False ))
            self .config_plus_inequalities =bool (data .get ("plus_inequalities",False ))
            if self .config_plus_inequalities :
                self .config_plus_missing_operand =False
            mm =data .get ("plus_mixed_ops")
            if isinstance (mm ,dict ):
                for k ,v in mm .items ():
                    op =legacy_operation_name (k )
                    if op in self .config_plus_mixed_ops and isinstance (v ,bool ):
                        self .config_plus_mixed_ops [op ]=v
            self .restore_initial_level () 
            if "fullscreen"in data :
                self .fullscreen =bool (data ["fullscreen"])
            if "window_mode"in data and str (data ["window_mode"])in WINDOWED_SIZES :
                self .window_mode =str (data ["window_mode"])
            if "music_volume"in data :
                self .music_volume =max (0 ,min (100 ,int (data ["music_volume"])))
            if "effects_volume"in data :
                self .sfx_volume =max (0 ,min (100 ,int (data ["effects_volume"])))
            if "volume_musica"in data :
                self .music_volume =max (0 ,min (100 ,int (data ["volume_musica"])))
            if "volume_effetti"in data :
                self .sfx_volume =max (0 ,min (100 ,int (data ["volume_effetti"])))
        else :
        # Legacy format
            self .config_gender =data .get ("genere",self .config_gender )
            self .auto_timeout =data .get ("timeout",self .auto_timeout )
            for op in self .config_by_operation :
                pool_len =20 if op =="moltiplicazione"else 200
                self .config_by_operation [op ]["pool_a"]=normalize_pool_list (data .get ("pool_a",self .config_by_operation [op ]["pool_a"]),pool_len )
                self .config_by_operation [op ]["pool_b"]=normalize_pool_list (data .get ("pool_b",self .config_by_operation [op ]["pool_b"]),pool_len )
                self .config_by_operation [op ]["pool_c"]=list (self .config_by_operation [op ]["pool_b"])
                self .config_by_operation [op ]["domande"]=data .get ("domande",self .config_by_operation [op ]["domande"])
                self .config_by_operation [op ]["swap"]=data .get ("swap",self .config_by_operation [op ]["swap"])
                self .config_by_operation [op ]["timeout"]=data .get ("timeout",self .config_by_operation [op ]["timeout"])
            self .config_by_operation ["divisione"]["risultato_intero"]=data .get ("risultato_intero",self .config_by_operation ["divisione"]["risultato_intero"])
        self .story_timeout_reduction =bool (data .get ("story_timeout_reduction",True ))
        self .config =self .config_by_operation [self .config_operation ]
        try :
            pygame .mixer .music .set_volume (self .music_volume /100 )
        except pygame .error :
            pass

    def sessions_path (self ):
        nome =sanitize_profile_name (self .current_profile )or ".fallback"
        prof_dir =os .path .join (PROFILES_DIR ,nome )
        os .makedirs (prof_dir ,exist_ok =True )
        return os .path .join (prof_dir ,"sessions.txt")

    def reset_game_state (self ):
        self .mode ="auto"
        self .tutorial_active =False 
        self ._mode_before_tutorial =self .mode
        self .pool_a =list (range (0 ,10 ))
        self .pool_b =list (range (0 ,10 ))
        self .pool_c =list (range (0 ,10 ))
        self .total_questions =10 
        self .questions_asked =0 
        self .lives =WIZARD_LIVES 
        self .level =0 
        self .is_correct =0 
        self .a =0
        self .b =0
        self .c =0
        self ._operands_fallback =False 
        self ._from_queue =False 
        self ._prev_from_queue =False 
        self ._no_queue_next =False 
        self .prev_a =-1 
        self .prev_b =-1 
        self .prev_c =None 
        self .expected_result =0 
        self .input_utente =""
        self .monster_progress =0.0 
        self .monster_x =CANVAS_WIDTH +30 
        self .monster_hit =False 
        self .monster_fade_start =0 
        self .monster_anim_frame =0 
        self .hit_timer =0 
        self .question_active =False 
        self .feedback =None 
        self .feedback_timer =0 
        self .zap_timer =0 
        self .zap_reverse =False 
        self .player_hit =False 
        self .player_shake =False 
        self .game_over =False 
        self .question_start =0 
        self .timeout_handled =False 
        self .consecutive_correct =0 
        self .heart_reward_active =False 
        self .heart_reward_start =0 

        self .missing_operand =None 
        self .inequality_symbol =None 
        self .inequality_value =None 
        self .expected_choice =None 
        self .choice_cursor =None 
        self .choice_rects =[ ]
        self .boss_active =False 
        self .boss_phase =None 
        self .boss_x =0.0 
        self .boss_start_x =0.0 
        self .boss_end_x =0.0 
        self .boss_y =0 
        self .boss_progress =0.0 
        self .boss_questions_asked =0 
        self .boss_total_questions =10 
        self .boss_timeout =60 
        self .boss_frames =[]
        self .boss_hit_img =None 
        self .boss_defeated_img =None 
        self .boss_hit =False 
        self .boss_fade_start =0 
        self .boss_in_dir ="dx"
        self .boss_flip =False 
        self .boss_anim_frame =0 
        self .boss_anim_speed =1000 
        self .boss_hit_start =0 
        self .boss_defeated_start =0 
        self .boss_defeated_timer =0 
        self .boss_entrance_start =0 
        self .boss_shake_start =0 
        self .boss_paused_ms =0 
        self .boss_pause_start =0 

        self .scene_phase =None 
        self .scene_data =None 
        self .scene_npcs =[]
        self .scene_start =0 
        self .scene_exit_start =0 
        self .scene_dialogue_idx =0 
        self .scene_dialogue_start =0 
        self .scene_on_complete =None 
        self .level_scene_before =None 
        self .level_scene_after =None 
        self .level_is_scene =False 

        self .menu_cursor =0 
        self .options_cursor =0 
        self .menu_btn_rects =[ ]
        self .menu_profile_rect =None 
        self .menu_exit_rect =None 
        self .options_btn_rects =[ ]
        self .options_back_rect =None 
        self .repo_link_rect =None 
        self .confirm_yes_rect =None 
        self .confirm_no_rect =None 

        self .config_cursor_row =0 
        self .config_cursor_col =0 
        self .config_cursor_subrow =0 

        self .answer_times =[]
        self .monster_times =[]
        self .boss_times =[]
        self .current_block =[]
        self .reinforcement_queue =deque ()
        self .stats ={}

        self .challenge_operation =legacy_operation_name (self .config_story_operation )
        self .challenge_total =CHALLENGE_TOTAL_OPTIONS [0]
        self .challenge_cursor =0
        self .challenge_publish =False
        self .challenge_uploading =False
        self .challenge_upload_message =""
        self .challenge_report =None
        self .challenge_op_buttons =[]
        self .challenge_total_buttons =[]
        self .challenge_confirm_rect =None
        self .challenge_yes_rect =None
        self .challenge_no_rect =None

        self .leaderboard_total =CHALLENGE_TOTAL_OPTIONS [0]
        self .leaderboard_operation =LEADERBOARD_DEFAULT_OPERATION
        self .leaderboard_bg =None
        self .leaderboard_rows =[]
        self .leaderboard_loading =False
        self .leaderboard_error =""
        self .leaderboard_scroll =0
        self .player_exit_to_menu =False

    def show_config (self ):
        self .set_state (GAME_STATE_CONFIG_FIXED ,reset_scene =True )
        self .config =self .config_by_operation [self .config_operation ]
        self .config_cursor_row =0 
        self .config_cursor_col =0 
        self .config_cursor_subrow =0 

    def _start_after_config (self ):
        if self .plus_unlocked and not self .tutorial_active :
            self .config_plus_cursor =0 
            self .set_state (GAME_STATE_CONFIG_PLUS ,reset_scene =True )
        else :
            self .start_game ()

    def _plus_three_active (self ):
        return self .config_plus_three_operands and not self .tutorial_active and self .mode !="challenge"

    def _mixed_active (self ):
        return self .mode =="fixed"and self .config_plus_mixed_operations and not self .tutorial_active 

    def _enabled_mixed_ops (self ):
        if not self .config_plus_mixed_operations :
            return [self .config_operation ]
        base =self .config_operation
        return [op for op in ["moltiplicazione","addizione","sottrazione","divisione"]if self .config_plus_mixed_ops .get (op )or op ==base ]or [base ]

    def _apply_missing_operand (self ):
        if self .config_plus_missing_operand and not self .tutorial_active and self .mode !="challenge":
            if self ._plus_three_active ():
                self .missing_operand =random .choice (["a","b","c"])
                self .expected_result =(self .a if self .missing_operand =="a"else self .b if self .missing_operand =="b"else self .c )
            else :
                self .missing_operand =random .choice (["a","b"])
                self .expected_result =self .a if self .missing_operand =="a"else self .b 
        else :
            self .missing_operand =None 

    def _inequality_active (self ):
        return bool (self .config_plus_inequalities )and not self .tutorial_active and self .mode !="challenge"

    def _choice_mode_active (self ):
        return self ._inequality_active ()and self .expected_choice is not None

    def _choice_options (self ):
        return [("VERO",True ),("FALSO",False )]

    def _inequality_pool_a (self ):
        if self .mode =="auto":
            return list (self .levels [self .effective_level ()]["pool_a"])
        return list (getattr (self ,"pool_a",[0 ]))

    def _inequality_result_range (self ):
        if self .mode =="auto":
            lv =self .levels [self .effective_level ()]
            return lv .get ("min_value"),lv .get ("max_value")
        return self .config .get ("risultato_minimo",0 ),self .config .get ("risultato_massimo",199 )

    def _apply_inequality (self ):
        self .inequality_symbol =None 
        self .inequality_value =None 
        self .expected_choice =None 
        if not self ._inequality_active ():
            return 
        correct =self .expected_result 
        if isinstance (correct ,float ):
            if not correct .is_integer ():
                return 
            correct =int (correct )
        correct =int (correct )
        lo ,hi =self ._inequality_result_range ()
        if lo is None :
            lo =0 
        if hi is None :
            hi =199 
        pool =self ._inequality_pool_a ()or [0 ]
        candidates =[ ]
        seen =set ()
        for x in pool :
            for sign in (1 ,-1 ):
                v =correct +sign *x 
                if v <0 or v <lo or v >hi :
                    continue 
                if v not in seen :
                    seen .add (v )
                    candidates .append (v )
        if not candidates :
            candidates =[correct ]
        value =random .choice (candidates )
        symbol =random .choice (["<",">"])
        self .inequality_symbol =symbol 
        self .inequality_value =value 
        self .expected_choice =(correct <value )if symbol =="<"else (correct >value )

    def challenge_available (self ):
        return bool (self .plus_unlocked )

    def show_challenge_config (self ):
        if not self .challenge_available ():
            return 
        self .challenge_cursor =0 
        self .challenge_publish =False 
        self .challenge_uploading =False 
        self .challenge_upload_message ="" 
        self .set_state (GAME_STATE_CHALLENGE_CONFIG ,reset_scene =True )

    def cycle_challenge_operation (self ,step ):
        ops =["moltiplicazione","addizione","sottrazione","divisione"]
        idx =ops .index (self .challenge_operation )if self .challenge_operation in ops else 0 
        self .challenge_operation =ops [(idx +step )%len (ops )]

    def cycle_challenge_total (self ,step ):
        opts =list (CHALLENGE_TOTAL_OPTIONS )
        try :
            idx =opts .index (self .challenge_total )
        except ValueError :
            idx =0 
        self .challenge_total =opts [(idx +step )%len (opts )]

    def start_challenge (self ):
        entries =[]
        for src in (data_path ,resource_path ):
            path =src ("data/challenge.json")
            if os .path .exists (path ):
                loaded =load_json_file (path )
                if isinstance (loaded ,list )and loaded :
                    entries =loaded 
                    break
        if not entries :
            entries =[{"type":"level","background":"arena","monsters":list (range (1 ,12 )),"flying":[9 ,10 ,11 ]}]
        chosen_operation =self .challenge_operation 
        chosen_total =self .challenge_total 
        self .reset_game_state ()
        self .mode ="challenge" 
        self .challenge_operation =chosen_operation 
        if chosen_total not in CHALLENGE_TOTAL_OPTIONS :
            chosen_total =CHALLENGE_TOTAL_OPTIONS [0]
        self .challenge_total =chosen_total 
        self .challenge_publish =False 
        self .challenge_uploading =False 
        self .challenge_upload_message ="" 
        self .challenge_report =None 
        self .config_story_operation =chosen_operation 
        self .operation =chosen_operation 
        self .config =self .config_by_operation .get (chosen_operation ,self .config )
        self .integer_result =True if chosen_operation =="divisione"else self .config .get ("risultato_intero",True )
        self .levels =LEVELS .get (chosen_operation ,[])
        self .difficulty_position =0 
        self .level =0 
        self .total_questions =chosen_total 
        self .questions_per_level =chosen_total 
        self .timeout_limit =CHALLENGE_TIMEOUT 
        self .initial_timeout_limit =CHALLENGE_TIMEOUT 
        self .lives =WIZARD_LIVES 
        self .game_over =False 
        self .is_correct =0 
        self .questions_asked =0 
        self .question_active =False 
        self .feedback =None 
        self .wait_for_enter =False 
        self .consecutive_correct =0 
        self .heart_reward_active =False 
        self .heart_reward_start =0 
        self .answer_times =[]
        self .monster_times =[]
        self .boss_times =[]
        self .stats ={}
        self .wrong_questions =[]
        self .current_block =[]
        self .reinforcement_queue .clear ()
        self .story_entries =entries 
        self .num_story_levels =sum (1 for e in entries if normalize_story_entry (e ) .get ("type")=="level")
        self .story_idx =0 
        self .story_is_level =False 
        self .scene_phase =None 
        self .scene_data =None 
        self .scene_npcs =[]
        self .scene_on_complete =None 
        self .level_scene_before =None 
        self .level_scene_after =None 
        self .level_is_scene =False 
        self .story_monsters =list (range (1 ,12 ))
        self .story_flying_monsters =[]
        self .return_to_game =False 
        self .player_exit_retry =False 
        self .player_exit_reset_timeout =False 
        self .story_fade_alpha =255 
        self .story_fade_color =(0 ,0 ,0 )
        self .game_bg =self .bg 
        self .show_story ()

    def challenge_level_data (self ):
        return self .levels [challenge_level_index (self .questions_asked ,self .total_questions ,len (self .levels ))]

    def challenge_report_payload (self ):
        total_correct =sum (v ["corrette"]for v in self .stats .values ())
        total_wrong =sum (v ["sbagliate"]for v in self .stats .values ())
        average_time =sum (self .answer_times )/len (self .answer_times )if self .answer_times else 0 
        return build_challenge_report (self .current_profile ,self .profile_uuid ,self .config_gender ,self .challenge_operation ,self .total_questions ,total_correct ,total_wrong ,average_time ,sum (self .answer_times ) ,self .version )

    def upload_challenge_result (self ):
        if self .challenge_uploading :
            return 
        self .challenge_report =self .challenge_report_payload ()
        if not CHALLENGE_LEADERBOARD_URL :
            self .challenge_publish =True 
            self .challenge_upload_message ="Classifica online non configurata" 
            print (f"Sfida: risultato non pubblicato ({self .challenge_upload_message })")
            return 
        self .challenge_publish =True 
        self .challenge_uploading =True 
        self .challenge_upload_message ="Pubblicazione in corso..." 
        report =self .challenge_report 

        def worker ():
            ok ,message =post_challenge_report (CHALLENGE_LEADERBOARD_URL ,report )
            self .challenge_uploading =False 
            self .challenge_upload_message =message if ok else f"Pubblicazione non riuscita: {message }"
            print (f"Sfida: {self .challenge_upload_message }")

        threading .Thread (target =worker ,daemon =True ).start ()

    def end_challenge (self ):
        self .save_session ()
        self .challenge_report =self .challenge_report_payload ()
        self .challenge_publish =False 
        self .challenge_uploading =False 
        self .challenge_upload_message ="" 
        self .set_state (GAME_STATE_CHALLENGE_RESULT ,reset_scene =True )

    def show_leaderboard (self ,total =None ):
        if total is not None :
            if total not in CHALLENGE_TOTAL_OPTIONS :
                total =CHALLENGE_TOTAL_OPTIONS [0]
            self .leaderboard_total =total
        self .leaderboard_scroll =0
        self .leaderboard_rows =[]
        self .leaderboard_error =""
        self .leaderboard_loading =True
        bg_path =resource_path ("graphics/misc/background_challenge.png")
        if os .path .exists (bg_path ):
            self .leaderboard_bg =safe_load_image (bg_path ,(CANVAS_WIDTH ,CANVAS_HEIGHT ),convert_alpha =False )
        else :
            self .leaderboard_bg =self ._get_bg ("arena")or self .bg
        self .set_state (GAME_STATE_LEADERBOARD ,reset_scene =True )
        total =self .leaderboard_total
        operation =self .leaderboard_operation

        def worker ():
            ok ,result =fetch_challenge_leaderboard (CHALLENGE_LEADERBOARD_URL ,CHALLENGE_LEADERBOARD_ANON_KEY ,total ,operation )
            if ok :
                self .leaderboard_rows =dedupe_challenge_rows (result )
            else :
                self .leaderboard_error =result
            self .leaderboard_loading =False

        threading .Thread (target =worker ,daemon =True ).start ()

    def _leaderboard_pick_operation (self ,operation ):
        if operation ==self .leaderboard_operation :
            operation =None
        self .leaderboard_operation =operation
        self .show_leaderboard ()

    def _leaderboard_layout (self ):
        vis =LEADERBOARD_VISIBLE_ROWS
        pane_h =LEADERBOARD_HEADER_H +vis *LEADERBOARD_ROW_H
        pane_w =LEADERBOARD_PANE_W
        pane_x =(CANVAS_WIDTH -pane_w )//2
        top =170
        limit =CANVAS_HEIGHT -160
        pane_top =top +max (0 ,(limit -top -pane_h )//2 )
        return pane_x ,pane_w ,pane_top ,pane_h ,vis

    def _leaderboard_scroll (self ,delta ):
        if not self .leaderboard_rows :
            self .leaderboard_scroll =0
            return
        vis =self ._leaderboard_layout ()[4]
        max_scroll =max (0 ,len (self .leaderboard_rows )-vis )
        self .leaderboard_scroll =max (0 ,min (max_scroll ,self .leaderboard_scroll +delta ))

    def start_game (self ):
        self .set_state (GAME_STATE_GAME ,reset_scene =True )
        self .game_over =False 
        self .lives =WIZARD_LIVES 
        self .timeout_limit =self .auto_timeout if self .mode =="auto"else self .config ["timeout"]
        if self .mode =="auto":
            self .initial_timeout_limit =self .auto_timeout 
            self .levels =LEVELS [self .config_story_operation ]
            self .level =self .initial_level 
        self .story_idx =0 
        self .story_is_level =False 
        self .scene_phase =None 
        self .scene_data =None 
        self .scene_npcs =[]
        self .scene_on_complete =None 
        self .level_scene_before =None 
        self .level_scene_after =None 
        self .level_is_scene =False 
        self .story_monsters =list (range (1 ,9 ))
        self .story_flying_monsters =[]
        self .story_fade_speed =8 
        self .story_next_bg =self .bg 
        self .story_from_bg =None 
        self .story_fade_alpha =0 
        self .story_phase ="show"
        self .story_fade_color =(0 ,0 ,0 )
        self .story_object_img =None 
        self .story_object_alpha =0 
        self .story_first_step =True 
        self .consecutive_correct =0 
        self .heart_reward_active =False 
        self .heart_reward_start =0 
        self .answer_times =[]
        self .monster_times =[]
        self .boss_times =[]
        self .current_block =[]
        self .reinforcement_queue =deque ()
        self .stats ={}
        self .questions_asked =0 
        self .question_active =False 
        self .feedback =None 
        self .wait_for_enter =False 
        self .prev_a =-1 
        self .prev_b =-1 
        self .prev_c =None 
        self .game_over =False 
        if self .mode =="fixed":
            if self ._bg_names :
                bg_name =random .choice (self ._bg_names )
                self .game_bg =self ._get_bg (bg_name )or self .bg 
            else :
                self .game_bg =self .bg 
            self ._prune_backgrounds ()
            self .player_in_dir ="sx"
            self .player_out_dir ="dx"
            self .player_entrance =True 
            self .monster_in_dir ="dx"
            self .player_flip =False 
            self .player_stand_x =112
            self .operation =self .config_operation
            self .op1 =None
            self .op2 =None
            self .integer_result =self .config .get ("risultato_intero",True )
            if self .config_operation =="divisione":
                self .integer_result =True 
            division =self .config_operation =="divisione"
            pool_range =range (20 )if self .config_operation =="moltiplicazione"else range (200 )
            self .pool_a =[n for n in pool_range if self .config ["pool_a"][n ]]
            self .pool_b =[n for n in pool_range if self .config ["pool_b"][n ]]
            self .pool_c =[n for n in pool_range if self .config ["pool_c"][n ]]
            if not self .pool_a :
                self .pool_a =[0 ]
            if not self .pool_b :
                self .pool_b =[0 ]
            if not self .pool_c :
                self .pool_c =[0 ]
            self .total_questions =self .config ["domande"]
            self .swap_operandi =True if self .operation in ("sottrazione","divisione")else self .config ["swap"]
            training_cfg =LEVELS .get ("training",{}).get (self .config_operation ,{})
            self .training_monsters =training_cfg .get ("monsters",list (range (1 ,9 )))
            self .training_flying_monsters =training_cfg .get ("flying",[])
            self ._ensure_monsters (self .training_monsters )
        if self .mode =="auto"and self .story_entries :
            op_cfg =self .config_by_operation .get (self .config_story_operation ,{})
            self .operation =self .config_story_operation 
            self .config =self .config_by_operation .get (self .config_story_operation ,self .config )
            self .integer_result =op_cfg .get ("risultato_intero",True )
            if self .initial_level >0 :
                self .state =GAME_STATE_LOADING
                self .loading_start =pygame .time .get_ticks ()
            else :
                self .show_story ()
        else :
            self .state =GAME_STATE_LOADING
            self .loading_start =pygame .time .get_ticks ()
            self .loading_training =True

    def effective_level (self ):
        return min (self .difficulty_position +self .level ,len (self .levels )-1 )

    def max_difficulty_position (self ):
        total =len (LEVELS .get (self .config_story_operation ,[]))
        skip =max (0 ,self .min_difficulty_position ()-1 )
        return max (0 ,total -self .num_story_levels +skip )

    def min_difficulty_position (self ):
        if self .config_story_operation =="divisione":
            return 6 
        return 0 

    def set_difficulty_position (self ,value ):
        min_dp =self .min_difficulty_position ()
        max_dp =self .max_difficulty_position ()
        self .difficulty_position =max (min_dp ,min (max_dp ,value ))
        self .difficulty_position_by_op [self .config_story_operation ]=self .difficulty_position

    def restore_difficulty_position (self ):
        saved =self .difficulty_position_by_op .get (self .config_story_operation ,self .min_difficulty_position ())
        self .set_difficulty_position (saved ) 

    def max_initial_level (self ):
        if self .story_completed .get (self .config_story_operation ,False ):
            return self .num_story_levels -1 
        prog =max (0 ,self .story_progress .get (self .config_story_operation ,0 ))
        return max (0 ,min (self .num_story_levels -1 ,prog ))

    def _propose_initial_level (self ):
        self .initial_level =self .max_initial_level ()
        self .initial_level_by_op [self .config_story_operation ]=self .initial_level

    def set_initial_level (self ,value ):
        self .initial_level =max (0 ,min (self .max_initial_level (),value ))
        self .initial_level_by_op [self .config_story_operation ]=self .initial_level

    def restore_initial_level (self ):
        self .set_initial_level (self .initial_level_by_op .get (self .config_story_operation ,self .max_initial_level ()))

    def _update_difficulty_from_mouse (self ,mx ):
        if not hasattr (self ,'diff_bar_rect'):
            return
        bar =self .diff_bar_rect
        min_dp =self .min_difficulty_position ()
        max_dp =self .max_difficulty_position ()
        dp_range =max (1 ,max_dp -min_dp )
        ratio =(mx -bar .x )/max (1 ,bar .w )
        new_pos =min_dp +round (ratio *dp_range )
        if new_pos !=self .difficulty_position :
            self .set_difficulty_position (new_pos )
            self .set_initial_level (self .initial_level )
            self .save_profile_config ()

    def is_last_story_level (self ):
        return self .level >=self .num_story_levels -1 

    def start_level (self ):
        if self .current_music !="level":
            self .switch_music ("level")
        if self .mode =="auto":
            lv =self .level
            self .questions_per_level =1 if self .tutorial_active else random .randint (8 +lv ,15 +lv )
        self .questions_asked =0 
        self .answer_times =[]
        self .monster_times =[]
        self .boss_times =[]
        self .wrong_questions =[]
        self .current_block =[]
        self .timeout_handled =False 
        self .scene_data =None 
        self .scene_phase =None 
        self .scene_npcs =[]
        self .player_hit =False 
        self .hit_timer =0 
        self .player_shake =False 
        self .zap_timer =0 
        self .zap_reverse =False 
        self .monster_hit =False 
        if self .player_entrance :
            self .character_entry =True 
            self .character_entry_start =pygame .time .get_ticks ()
            start_x =-150 if self .player_in_dir =="sx"else CANVAS_WIDTH +40 
            self .character_entry_x =start_x 
        else :
            if self .level_is_scene :
                if self .level_scene_before :
                    self .start_scene (self .level_scene_before ,"scena_end")
                else :
                    self .end_scena ()
            else :
                self .new_question ()

    def show_story (self ):
        if self .story_idx >=len (self .story_entries ):
            self .set_state (GAME_STATE_GAME_OVER ,reset_scene =True )
            return 
        entry =normalize_story_entry (self .story_entries [self .story_idx ])
        if not isinstance (entry ,dict ):
            entry ={"type":"text","text":str (entry )}
        entry_type =entry .get ("type","text")
        if entry_type in ("level","scene"):
            self .set_state (GAME_STATE_STORY ,reset_scene =True )
            self .story_is_level =True 
            self .level_is_scene =(entry_type =="scene")
            if not self .level_is_scene :
                self .story_monsters =entry .get ("monsters",list (range (1 ,9 )))
                self .story_flying_monsters =entry .get ("flying",[])
                self ._ensure_monsters (self .story_monsters )
                if self .current_music !="level":
                    self .switch_music ("level")
            bg_name =entry .get ("background",entry .get ("bg","game"))
            self .story_next_bg =self ._get_bg (bg_name )or self .bg 
            self .story_from_bg =self .game_bg 
            self .game_bg =self .story_next_bg 
            self .player_in_dir =entry .get ("player_in","sx")
            self .player_out_dir =entry .get ("player_out","dx")
            self .player_entrance =entry .get ("player_entrance","y")=="y"
            if not self .level_is_scene :
                self .monster_in_dir =entry .get ("monster_in","dx")
            self .player_flip =(self .player_in_dir =="dx")
            self .player_stand_x =(CANVAS_WIDTH -112 -self .char_w )if self .player_flip else 112 
            scenes =entry .get ("scenes",[])
            self .level_scene_before =next ((s for s in scenes if s .get ("when")=="before"),None )
            self .level_scene_after =next ((s for s in scenes if s .get ("when")=="after"),None )

            boss_name =entry .get ("boss")
            if not self .level_is_scene and boss_name and self ._get_boss_data ():
                self .boss_active =True 
                self .boss_phase =None 
                self .boss_in_dir =entry .get ("boss_in","dx")
                self .boss_flip =(self .boss_in_dir =="dx")
                self .boss_frames =[pygame .transform .flip (f ,True ,False )for f in self .boss_data ["walk"]]if self .boss_flip else self .boss_data ["walk"]
                self .boss_hit_img =pygame .transform .flip (self .boss_data ["hit"],True ,False )if self .boss_flip else self .boss_data ["hit"]
                self .boss_defeated_img =pygame .transform .flip (self .boss_data ["defeated"],True ,False )if self .boss_flip else self .boss_data ["defeated"]
                self .boss_hit =False 
                self .boss_fade_start =0 
                self .boss_questions_asked =0 
                self .boss_progress =0.0 
                self .boss_anim_frame =0 
                boss_w =self .boss_hit_img .get_width ()
                if self .boss_in_dir =="dx":
                    self .boss_end_x =float (CANVAS_WIDTH -112 -boss_w )
                    self .boss_start_x =float (CANVAS_WIDTH +15 )
                else :
                    self .boss_end_x =112.0 
                    self .boss_start_x =float (-boss_w -45 )
                self .boss_x =self .boss_start_x 
            else :
                self .boss_active =False 

            self .story_text_full =""
            self .story_characters_shown =0 
            self .story_object_img =None 
            self .story_object_alpha =0 
            if self .story_fade_alpha >=255 :
                self .game_bg =self .story_next_bg 
                self .story_from_bg =None 
                self ._prune_backgrounds ()
                self .story_phase ="enter"
                self .story_fade_alpha =255 
                self .story_fade_speed =8 
            else :
                self .story_fade_alpha =0 
                self .story_fade_color =(0 ,0 ,0 )
                self .story_phase ="exit"
                self .story_fade_speed =8 
        else :
            self .set_state (GAME_STATE_STORY ,reset_scene =True )
            text_bg_name =entry .get ("background",entry .get ("bg","game"))
            self .story_next_bg =self ._get_bg (text_bg_name )or self .bg 
            self .game_bg =self .story_next_bg 
            self ._prune_backgrounds ()
            raw_text =entry .get ("text","")
            raw_text =raw_text .replace ("NOMEPROFILOINUSO",self .current_profile )
            m =self .config_gender =="M"
            self .story_text_full =re .sub (r'-([^-]+)-([^-]+)-',lambda g :g .group (1 )if m else g .group (2 ),raw_text )
            self .story_characters_shown =0 
            self .story_typing_accum =0.0 
            obj_file =entry .get ("object")
            self .story_object_img =None 
            self .story_object_alpha =0 
            if obj_file :
                if obj_file .startswith ("pendant"):
                    element =STORY_ELEMENTS .get (self .config_story_operation ,"water")
                    obj_file ="pendant_%s.png"%element 
                    obj_img =safe_load_image (resource_path (os .path .join ("graphics","misc",obj_file )))
                    ow ,oh =obj_img .get_size ()
                    s =1.2
                    obj_img =pygame .transform .scale (obj_img ,(max (1 ,int (ow *s )),max (1 ,int (oh *s ))))
                else :
                    obj_img =safe_load_image (resource_path (os .path .join ("graphics","misc",obj_file )))
                    ow ,oh =obj_img .get_size ()
                    if oh >450 :
                        s =450 /oh 
                        obj_img =pygame .transform .scale (obj_img ,(max (1 ,int (ow *s )),450 ))
                self .story_object_img =obj_img 
            if self .story_first_step :
                self .story_fade_alpha =255 
                self .story_fade_color =(255 ,255 ,255 )
                self .story_phase ="enter"
                self .story_fade_speed =1 
                self .story_first_step =False 
            elif self .story_fade_alpha >=255 and self .story_fade_color ==(255 ,255 ,255 ):
                self .story_fade_alpha =255 
                self .story_fade_color =(255 ,255 ,255 )
                self .story_phase ="enter"
                self .story_fade_speed =3 
            else :
                self .story_fade_alpha =80 
                self .story_fade_color =(0 ,0 ,0 )
                self .story_phase ="enter"
                self .story_fade_speed =3 

    def load_npc_scene (self ,scene ):
        self .scene_data =scene 
        self .scene_npcs =[]
        npc_dir =resource_path ("graphics/npcs")
        ref_h =self .char_h if hasattr (self ,"char_h")and self .char_h else 146 
        def fit (frames ):
            out =[]
            for f in frames :
                if f .get_height ()==ref_h :
                    out .append (f )
                else :
                    w =max (1 ,int (f .get_width ()*ref_h /f .get_height ()))
                    out .append (pygame .transform .scale (f ,(w ,ref_h )))
            return out 
        for i ,n in enumerate (scene .get ("npcs",[])):
            sheet_name =n .get ("sheet")
            if sheet_name :
                sheet_path =os .path .join (npc_dir ,sheet_name if sheet_name .lower ().endswith (".png")else sheet_name +".png")
                walk =fit (self .load_spritesheet (sheet_path ,100 ,4 ,row =0 ,rows =2 ,cols =4 ,frame_offset =0 ,flip_x =False ,scale =False ))
                poses =fit (self .load_spritesheet (sheet_path ,100 ,4 ,row =1 ,rows =2 ,cols =4 ,frame_offset =0 ,flip_x =False ,scale =False ))
            else :
                poses =fit ([safe_load_image (os .path .join (npc_dir ,fname ))for fname in n .get ("frames",[])])
                walk =poses [:4 ]if len (poses )>=4 else poses 
            if not poses :
                continue 
            frame0 =poses [0 ]
            pos =n .get ("pos","left")
            if isinstance (pos ,str ):
                if pos =="center":
                    end_x =float (CANVAS_WIDTH //2 -frame0 .get_width ()//2 )
                elif pos =="right":
                    end_x =float (CANVAS_WIDTH -112 -frame0 .get_width ())
                else :
                    end_x =112.0 
            else :
                end_x =float (pos )
            direzione =n .get ("in","sx")
            if direzione =="dx":
                start_x =float (CANVAS_WIDTH +40 )
            else :
                start_x =float (-frame0 .get_width ()-120 )
            out_side =n .get ("out")
            has_out =out_side is not None 
            if out_side is None :
                out_side ="dx"if direzione =="sx"else "sx"
            flip_in =direzione =="dx"
            flip_out =out_side =="sx"
            if direzione ==out_side :
                flip_out =not flip_in 
            if out_side =="sx":
                exit_x =float (-frame0 .get_width ()-120 )
            else :
                exit_x =float (CANVAS_WIDTH +40 )
            self .scene_npcs .append ({
            "id":n .get ("id",f"npc{i }"),
            "walk":walk ,
            "poses":poses ,
            "poses_idle":[pygame .transform .scale (f ,(max (1 ,f .get_width ()),max (1 ,f .get_height ()-2 )))for f in poses ],
            "pose_idx":0 ,
            "walk_idx":0 ,
            "x":start_x ,
            "start_x":start_x ,
            "end_x":end_x ,
            "has_out":has_out ,
            "exit_x":exit_x ,
            "flip_in":flip_in ,
            "flip_out":flip_out ,
            "y_off":n .get ("y_off",0 ),
            "offset":i *600 ,
            })

    def npc_idle_frame (self ,npc ,now =None ):
        now =now if now is not None else pygame .time .get_ticks ()
        frame_idx =(now //400 )%2 
        return npc ["poses_idle" if frame_idx else "poses"][npc ["pose_idx"]]

    def start_scene (self ,scene ,on_complete ):
        self .load_npc_scene (scene )
        self .scene_phase =SCENE_PHASE_ENTER
        self .scene_start =pygame .time .get_ticks ()
        self .scene_dialogue_idx =0 
        self .scene_dialogue_start =0 
        self .scene_on_complete =on_complete 

    def finish_scene (self ):
        self .scene_data =None 
        self .scene_phase =None 
        self .scene_npcs =[n for n in self .scene_npcs if not n ["has_out"]]
        on_complete =normalize_game_state (self .scene_on_complete )
        self .scene_on_complete =None 
        if on_complete =="question":
            self .new_question ()
        elif on_complete ==GAME_STATE_LEVEL_COMPLETE:
            if self .tutorial_active :
                self .player_exit_start =pygame .time .get_ticks ()
                self .player_exit_x =112 
                self .set_state (GAME_STATE_PLAYER_EXIT ,reset_scene =True )
            else :
                self .save_session ()
                self .set_state (GAME_STATE_LEVEL_COMPLETE ,reset_scene =True )
        elif on_complete in ("scene_end","scena_end"):
            self .end_scene ()

    def end_scene (self ):
        if self .player_out_dir in ("sx","dx"):
            self .return_to_game =True 
            self .player_exit_start =pygame .time .get_ticks ()
            self .player_exit_x =112 
            self .set_state (GAME_STATE_PLAYER_EXIT ,reset_scene =True )
        else :
            self .story_idx +=1 
            self .show_story ()

    end_scena =end_scene

    def scene_chars_shown (self ):
        if self .scene_dialogue_start ==0 :
            return 0 
        return (pygame .time .get_ticks ()-self .scene_dialogue_start )//40 

    def resolve_scene_speaker (self ,who ):
        if who in ("player","io")or who ==-1 :
            return ("player",None )
        if isinstance (who ,int )and 0 <=who <len (self .scene_npcs ):
            return ("npc",self .scene_npcs [who ])
        if isinstance (who ,str ):
            for n in self .scene_npcs :
                if n ["id"]==who :
                    return ("npc",n )
        return ("missing",None )

    def set_scene_dialogue (self ,idx ):
        self .scene_dialogue_idx =idx 
        self .scene_dialogue_start =pygame .time .get_ticks ()
        dialogues =self .scene_data .get ("dialogues",[])if self .scene_data else []
        if idx <len (dialogues ):
            n =dialogues [idx ]
            who =n .get ("who",0 )
            kind ,speaker =self .resolve_scene_speaker (who )
            if kind =="npc"and speaker :
                pose =n .get ("frame",speaker ["pose_idx"])
                pose =max (0 ,min (len (speaker ["poses"])-1 ,int (pose )))
                speaker ["pose_idx"]=pose

    def advance_scene_dialogue (self ):
        dialogues =self .scene_data .get ("dialogues",[])if self .scene_data else []
        if self .scene_dialogue_idx >=len (dialogues ):
            return 
        text_value =self .scene_dialogue_text (dialogues [self .scene_dialogue_idx ])
        if self .scene_chars_shown ()<len (text_value ):
            self .scene_dialogue_start =pygame .time .get_ticks ()-(len (text_value )*40 )
            return 
        if self .scene_dialogue_idx +1 >=len (dialogues ):
            if any (npc ["has_out"]for npc in self .scene_npcs ):
                self .scene_phase ="exit"
                self .scene_exit_start =pygame .time .get_ticks ()
            else :
                self .finish_scene ()
        else :
            self .set_scene_dialogue (self .scene_dialogue_idx +1 )

    def scene_dialogue_text (self ,line ):
        text_value =line .get ("text","")
        text_value =text_value .replace ("NOMEPROFILOINUSO",self .current_profile )
        m =self .config_gender =="M"
        return re .sub (r'-([^-]+)-([^-]+)-',lambda g :g .group (1 )if m else g .group (2 ),text_value )

    def draw_speech_bubble (self ):
        dialogues =self .scene_data .get ("dialogues",[])if self .scene_data else []
        if self .scene_dialogue_idx >=len (dialogues ):
            return 
        line =dialogues [self .scene_dialogue_idx ]
        who =line .get ("who",0 )
        kind ,speaker =self .resolve_scene_speaker (who )
        if kind =="player":
            img =self .char_data .get (self .config_gender ,self .char_data ["F"])["idle"][0 ]
            img_w ,img_h =img .get_size ()
            nx =self .player_stand_x
            ny =CANVAS_HEIGHT //2 -img_h //2 +195 
        elif kind =="npc"and speaker :
            frame =speaker ["poses"][speaker ["pose_idx"]]
            img_w ,img_h =frame .get_size ()
            nx =speaker ["x"]
            ny =CANVAS_HEIGHT //2 -img_h //2 +195 +speaker ["y_off"]
        else :
            return 
        text_value =self .scene_dialogue_text (line )
        shown =text_value [:self .scene_chars_shown ()]
        font =self .font_small 
        max_w =780 
        lines =[]
        for para in shown .split ("\n"):
            words =para .split ()
            if not words :
                lines .append ("")
                continue 
            cur =""
            for w in words :
                t =cur +" "+w if cur else w 
                if font .size (t )[0 ]>max_w :
                    lines .append (cur )
                    cur =w 
                else :
                    cur =t 
            lines .append (cur )
        bubble_w =max_w +60 
        line_h =font .get_height ()+9 
        bubble_h =max (66 ,len (lines )*line_h +33 )
        bubble_x =int (nx +img_w //2 -bubble_w //2 )
        bubble_x =max (15 ,min (CANVAS_WIDTH -bubble_w -15 ,bubble_x ))
        bubble_y =int (ny -bubble_h -21 )
        tail_x =int (nx +img_w //2 -bubble_x )
        surf_h =bubble_h +27 
        bubble_surf =pygame .Surface ((bubble_w ,surf_h ),pygame .SRCALPHA )
        pygame .draw .rect (bubble_surf ,(255 ,255 ,255 ,240 ),(0 ,0 ,bubble_w ,bubble_h ),border_radius =21 )
        pygame .draw .polygon (bubble_surf ,(255 ,255 ,255 ,240 ),[(tail_x -21 ,bubble_h ),(tail_x +21 ,bubble_h ),(tail_x ,bubble_h +27 )])
        self .screen .blit (bubble_surf ,(bubble_x ,bubble_y ))
        y =bubble_y +21 
        for ln in lines :
            surf =font .render (ln ,True ,(20 ,20 ,35 ))
            self .screen .blit (surf ,(bubble_x +60 ,y ))
            y +=line_h 
        if self .scene_chars_shown ()>=len (text_value ):
            self .draw_text_shadow (self .font_small ,"Premi INVIO per continuare",WHITE ,center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -60 ),offset =1 )

    def _new_distinct_pair (self ):
        prev =(self .prev_a ,self .prev_b )
        a ,b =None ,None
        fb =False
        if self .mode =="auto":
            lv =self .effective_level ()
            lv_data =self .levels [lv ]
            for _ in range (20 ):
                a ,b ,fb ,from_queue =select_operands (lv_data ["pool_a"],lv_data ["pool_b"],deque (),self .operation ,self .integer_result ,min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
                if (a ,b )!=prev :
                    return a ,b ,fb
        elif self .mode =="challenge":
            lv_data =self .challenge_level_data ()
            for _ in range (20 ):
                a ,b ,fb ,from_queue =select_operands (lv_data ["pool_a"],lv_data ["pool_b"],deque (),self .operation ,self .integer_result ,min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
                if (a ,b )!=prev :
                    return a ,b ,fb
        else :
            for _ in range (20 ):
                a ,b ,fb ,from_queue =select_operands (
                self .pool_a ,
                self .pool_b ,
                deque () ,
                self .operation ,
                self .integer_result ,
                min_value =self .config .get ("risultato_minimo",0 ),
                max_value =self .config .get ("risultato_massimo",199 ),
                carry_prob =self .config .get ("riporto",0 )/100 if self .operation =="addizione"else None ,
                borrow_prob =self .config .get ("prestito",0 )/100 if self .operation =="sottrazione"else None ,
                )
                if (a ,b )!=prev :
                    return a ,b ,fb
        return a ,b ,fb 

    def _new_distinct_triple (self ):
        prev =(self .prev_a ,self .prev_b ,self .prev_c )
        a ,b ,c =self .a ,self .b ,self .c 
        fb =True
        if self .mode =="auto":
            lv =self .effective_level ()
            lv_data =self .levels [lv ]
            for _ in range (20 ):
                a ,b ,c ,fb ,from_queue =select_three_operands (lv_data ["pool_a"],lv_data ["pool_b"],deque (),self .operation ,self .integer_result ,pool_c =lv_data .get ("pool_c",lv_data ["pool_b"]),min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
                if (a ,b ,c )!=prev :
                    return a ,b ,c ,fb
        else :
            for _ in range (20 ):
                a ,b ,c ,fb ,from_queue =select_three_operands (self .pool_a ,self .pool_b ,deque (),self .operation ,self .integer_result ,pool_c =self .pool_c ,min_value =self .config .get ("risultato_minimo",0 ),max_value =self .config .get ("risultato_massimo",199 ),carry_prob =self .config .get ("riporto",0 )/100 if self .operation =="addizione"else None ,borrow_prob =self .config .get ("prestito",0 )/100 if self .operation =="sottrazione"else None )
                if (a ,b ,c )!=prev :
                    return a ,b ,c ,fb
        return a ,b ,c ,fb 

    def new_question (self ):
        if self .lives <=0 :
            return 

        if self .boss_active and self .boss_phase =="fight":
            if self .boss_questions_asked >=self .boss_total_questions :
                self .boss_phase ="defeated"
                self .boss_defeated_start =pygame .time .get_ticks ()
                self .boss_defeated_timer =0 
                return 
            self .prev_a ,self .prev_b ,self .prev_c =self .a ,self .b ,self .c 
            lv =self .effective_level ()
            lv_data =self .levels [lv ]
            self .operation =self .config_story_operation 
            allow_queue =not self ._no_queue_next and not self ._prev_from_queue
            self ._no_queue_next =False
            three =self ._plus_three_active ()
            if three :
                self .a ,self .b ,self .c ,self ._operands_fallback ,self ._from_queue =select_three_operands (lv_data ["pool_a"],lv_data ["pool_b"],self .reinforcement_queue if allow_queue else deque (),self .operation ,self .integer_result ,pool_c =lv_data .get ("pool_c",lv_data ["pool_b"]),min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
            else :
                self .a ,self .b ,self ._operands_fallback ,self ._from_queue =select_operands (lv_data ["pool_a"],lv_data ["pool_b"],self .reinforcement_queue if allow_queue else deque (),self .operation ,self .integer_result ,min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
                if self .operation =="sottrazione"and self .a <self .b :
                    self .a ,self .b =self .b ,self .a 
            self ._prev_from_queue =self ._from_queue
            if three :
                if not self ._from_queue and (self .a ,self .b ,self .c )==(self .prev_a ,self .prev_b ,self .prev_c ):
                    self .a ,self .b ,self .c ,self ._operands_fallback =self ._new_distinct_triple () 
            else :
                if not self ._from_queue and (self .a ,self .b )==(self .prev_a ,self .prev_b ):
                    if self .operation =="divisione":
                        self .a ,self .b ,self ._operands_fallback =self ._new_distinct_pair () 
                    elif self .operation =="sottrazione":
                        self .a ,self .b ,self ._operands_fallback =self ._new_distinct_pair ()
                        if self .a <self .b :
                            self .a ,self .b =self .b ,self .a 
                    else :
                        self .a ,self .b =self .b ,self .a 
            self .expected_result =calculate_result3 (self .a ,self .b ,self .c ,self .operation ,self .integer_result )if three else calculate_result (self .a ,self .b ,self .operation ,self .integer_result )
            self ._apply_missing_operand ()
            self ._apply_inequality ()
            self .boss_questions_asked +=1 
            self .question_active =True 
            self .input_utente =""
            self .choice_cursor =None 
            self .wait_for_enter =False 
            self .monster_hit =False 
            self .boss_hit =False 
            self .monster_img =self .monster_frames [0 ]
            if self .boss_pause_start >0 :
                self .boss_paused_ms +=pygame .time .get_ticks ()-self .boss_pause_start 
                self .boss_pause_start =0 
            self .timeout_limit =self .boss_timeout 
            self .timeout_handled =False 
            self .feedback =None 
            self .feedback_timer =0 
            self .zap_timer =0 
            self .zap_reverse =False 
            self .player_hit =False 
            self .hit_timer =0 
            self .is_correct =False 
            return 

        self .prev_a ,self .prev_b ,self .prev_c =self .a ,self .b ,self .c 
        if self .mode =="challenge":
            if self .questions_asked >=self .total_questions :
                self .end_challenge ()
                return 
            lv_data =self .challenge_level_data ()
            self .operation =self .challenge_operation 
            allow_queue =not self ._no_queue_next and not self ._prev_from_queue
            self ._no_queue_next =False
            self .a ,self .b ,self ._operands_fallback ,self ._from_queue =select_operands (lv_data ["pool_a"],lv_data ["pool_b"],self .reinforcement_queue if allow_queue else deque (),self .operation ,self .integer_result ,min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
            if self .operation =="sottrazione"and self .a <self .b :
                self .a ,self .b =self .b ,self .a 
            self ._prev_from_queue =self ._from_queue
            self .questions_asked +=1
        elif self .mode =="auto":
            if self .questions_asked >=self .questions_per_level or (self .tutorial_active and self ._tutorial_passed ):
                if self .boss_active :
                    lv =self .level 
                    tempi_lv =self .stats .get (lv ,{}).get ("tempi",[])
                    if tempi_lv :
                        avg_time =sum (tempi_lv )/len (tempi_lv )
                        self .boss_timeout =max (10 ,math .ceil (avg_time )*11 )
                    else :
                        self .boss_timeout =60 
                    self .boss_phase ="shake"
                    self .boss_shake_start =pygame .time .get_ticks ()
                    self .boss_x =self .boss_start_x 
                    self .boss_entrance_start =0 
                    return 
                if self .mode =="auto"and self .level_scene_after :
                    self .start_scene (self .level_scene_after ,"level_complete")
                    return 
                self .save_session ()
                self .state =GAME_STATE_LEVEL_COMPLETE
                return 
            if self .tutorial_active :
                self .operation ="addizione"
                self .a ,self .b =2 ,1
                self ._from_queue =False 
                self ._prev_from_queue =False 
                self ._no_queue_next =False 
            else :
                lv =self .effective_level ()
                lv_data =self .levels [lv ]
                self .operation =self .config_story_operation 
                allow_queue =not self ._no_queue_next and not self ._prev_from_queue
                self ._no_queue_next =False
                if self ._plus_three_active ():
                    self .a ,self .b ,self .c ,self ._operands_fallback ,self ._from_queue =select_three_operands (lv_data ["pool_a"],lv_data ["pool_b"],self .reinforcement_queue if allow_queue else deque (),self .operation ,self .integer_result ,pool_c =lv_data .get ("pool_c",lv_data ["pool_b"]),min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
                else :
                    self .a ,self .b ,self ._operands_fallback ,self ._from_queue =select_operands (lv_data ["pool_a"],lv_data ["pool_b"],self .reinforcement_queue if allow_queue else deque (),self .operation ,self .integer_result ,min_value =lv_data .get ("min_value"),max_value =lv_data .get ("max_value"),carry_prob =lv_data .get ("carry"),borrow_prob =lv_data .get ("borrow"))
                    if self .operation =="sottrazione"and self .a <self .b :
                        self .a ,self .b =self .b ,self .a 
                self ._prev_from_queue =self ._from_queue
                self .questions_asked +=1
        else :
            if self .questions_asked >=self .total_questions :
                self .save_session ()
                self .player_exit_start =pygame .time .get_ticks ()
                self .player_exit_x =112 
                self .state =GAME_STATE_PLAYER_EXIT
                return 
            allow_queue =not self ._no_queue_next and not self ._prev_from_queue
            self ._no_queue_next =False
            if self ._mixed_active ():
                if self ._plus_three_active ():
                    self .a ,self .b ,self .c ,self .op1 ,self .op2 ,self ._operands_fallback ,self ._from_queue =select_mixed_triple (self .reinforcement_queue if allow_queue else deque (),self ._enabled_mixed_ops (),self .config_by_operation ,(self .prev_a ,self .prev_b ,self .prev_c ))
                else :
                    self .a ,self .b ,self .op1 ,self ._operands_fallback ,self ._from_queue =select_mixed_pair (self .reinforcement_queue if allow_queue else deque (),self ._enabled_mixed_ops (),self .config_by_operation ,(self .prev_a ,self .prev_b ))
                    self .operation =self .op1
                    self .op2 =None
            elif self ._plus_three_active ():
                self .a ,self .b ,self .c ,self ._operands_fallback ,self ._from_queue =select_three_operands (
                self .pool_a ,
                self .pool_b ,
                self .reinforcement_queue if allow_queue else deque () ,
                self .operation ,
                self .integer_result ,
                pool_c =self .pool_c ,
                min_value =self .config .get ("risultato_minimo",0 ),
                max_value =self .config .get ("risultato_massimo",199 ),
                carry_prob =self .config .get ("riporto",0 )/100 if self .operation =="addizione"else None ,
                borrow_prob =self .config .get ("prestito",0 )/100 if self .operation =="sottrazione"else None ,
                )
            else :
                self .a ,self .b ,self ._operands_fallback ,self ._from_queue =select_operands (
                self .pool_a ,
                self .pool_b ,
                self .reinforcement_queue if allow_queue else deque () ,
                self .operation ,
                self .integer_result ,
                min_value =self .config .get ("risultato_minimo",0 ),
                max_value =self .config .get ("risultato_massimo",199 ),
                carry_prob =self .config .get ("riporto",0 )/100 if self .operation =="addizione"else None ,
                borrow_prob =self .config .get ("prestito",0 )/100 if self .operation =="sottrazione"else None ,
                )
            self ._prev_from_queue =self ._from_queue
            if not self ._plus_three_active ():
                if self .swap_operandi and random .random ()<0.5 and not self ._from_queue :
                    if self .operation !="divisione"or not self .integer_result :
                        if self .operation !="sottrazione":
                            self .a ,self .b =self .b ,self .a 
            self .questions_asked +=1 

        three =self ._plus_three_active ()
        if not self ._mixed_active ():
            if three and not self ._from_queue and (self .a ,self .b ,self .c )==(self .prev_a ,self .prev_b ,self .prev_c ):
                self .a ,self .b ,self .c ,self ._operands_fallback =self ._new_distinct_triple () 
            elif not self .tutorial_active and not self ._from_queue and (self .a ,self .b )==(self .prev_a ,self .prev_b ):
                if self .operation =="divisione":
                    self .a ,self .b ,self ._operands_fallback =self ._new_distinct_pair ()
                elif self .a ==self .b :
                    if self .mode =="auto":
                        lv =self .effective_level ()
                        pool_a =self .levels [lv ]["pool_a"]
                        candidates =[n for n in pool_a if n !=self .a ]
                    elif self .mode =="challenge":
                        pool_a =self .challenge_level_data ()["pool_a"]
                        candidates =[n for n in pool_a if n !=self .a ]
                    else :
                        candidates =[n for n in self .pool_a if n !=self .a ]
                    if candidates :
                        self .a =random .choice (candidates )
                        self .b =random .choice (pool_a if self .mode in ("auto","challenge")else self .pool_a )
                else :
                    self .a ,self .b =self .b ,self .a 
                    if self .operation =="sottrazione":
                        self .a ,self .b ,self ._operands_fallback =self ._new_distinct_pair ()
                        if self .a <self .b :
                            self .a ,self .b =self .b ,self .a 
        if self ._mixed_active ()and three :
            self .expected_result =mixed_result (self .a ,self .op1 ,self .b ,self .op2 ,self .c )
        else :
            self .expected_result =calculate_result3 (self .a ,self .b ,self .c ,self .operation ,self .integer_result )if three else calculate_result (self .a ,self .b ,self .operation ,self .integer_result )
        self ._apply_missing_operand ()
        self ._apply_inequality ()
        if self .mode in ("auto","challenge"):
            wanted =self .story_monsters 
        else :
            wanted =self .training_monsters 
        for idx in wanted :
            self ._get_monster (idx )
        mostri_disponibili =[self .monsters [idx ]for idx in wanted if idx in self .monsters ]
        if not mostri_disponibili :
            self ._get_monster (1 )
            mostri_disponibili =[self .monsters [1 ]]
        scelto =random .choice ([m for m in mostri_disponibili if m is not self .previous_monster ])if len (mostri_disponibili )>1 else mostri_disponibili [0 ]
        self .previous_monster =scelto 
        self .monster_type ="fly"if scelto ["idx"]in (self .story_flying_monsters if self .mode in ("auto","challenge")else self .training_flying_monsters )else "walk"
        self .monster_y_offset =0 
        self .monster_frames =scelto ["frames"]
        self .monster_hit_img =scelto ["hit"]
        if self .monster_in_dir =="sx":
            self .monster_frames =[pygame .transform .flip (f ,True ,False )for f in self .monster_frames ]
            self .monster_hit_img =pygame .transform .flip (self .monster_hit_img ,True ,False )
        self .monster_img =self .monster_frames [0 ]
        self .input_utente =""
        self .choice_cursor =None 
        self .monster_progress =0.0 
        if self .monster_in_dir =="dx":
            self .monster_start_x =CANVAS_WIDTH +15 
        else :
            self .monster_start_x =-195 
        self .monster_end_x =(self .player_stand_x -187 )if self .monster_in_dir =="sx"else 337 
        self .monster_x =self .monster_start_x 
        self .monster_hit =False 
        self .player_hit =False 
        self .monster_anim_frame =0 
        self .question_active =True 
        self .feedback =None 
        self .feedback_timer =0 
        self .zap_timer =0 
        self .zap_reverse =False 
        self .wait_for_enter =False 
        self .timeout_handled =False 
        self .question_start =pygame .time .get_ticks ()

        if self .mode =="auto":
            richieste =5 +sum (range (1 ,self .level +1 ))
            fatte =sum (1 for esito ,_ in self .current_block if esito )
            self .remaining_questions =max (richieste -fatte ,0 )

    def handle_input (self ,event ):
        if event .type ==pygame .KEYDOWN and event .key ==pygame .K_F11 :
            self .fullscreen ,self .window_mode =self ._cycle_display_mode (False )
            self ._apply_display_mode ()
            self .setup_cursor ()
            self .save_profile_config ()
            return 
        if event .type ==pygame .VIDEORESIZE and not self .fullscreen :
            self ._resize_display ((event .w ,event .h ))
            return 
        if self .state ==GAME_STATE_SPLASH:
            if event .type in (pygame .KEYDOWN ,pygame .MOUSEBUTTONDOWN )and not self .splash_skip :
                self .splash_skip =True 
                self .splash_start =pygame .time .get_ticks ()
            return 
        if event .type ==pygame .KEYDOWN :
            if event .unicode and event .unicode .isalpha ():
                self .debug_buf =(self .debug_buf +event .unicode .lower ())[-5 :]
                if self .debug_buf =="debug":
                    self .debug =not self .debug 
                    self .debug_buf =""
            if self .state ==GAME_STATE_TUTORIAL_PROMPT:
                if event .key in (pygame .K_s ,pygame .K_y ,pygame .K_RETURN ,pygame .K_KP_ENTER ):
                    self .start_tutorial ()
                elif event .key in (pygame .K_n ,pygame .K_ESCAPE ):
                    self .state =GAME_STATE_MENU
                return 
            if self .state ==GAME_STATE_PROFILE_SELECT:
                if self .profile_input_mode :
                    if self .profile_gender_mode :
                        if event .key ==pygame .K_ESCAPE :
                            self .profile_gender_mode =False 
                        elif event .key ==pygame .K_f :
                            self .reset_profile_config ()
                            self .config_gender ="F"
                            nuovo =sanitize_profile_name (self .profile_input )
                            if not nuovo :
                                return 
                            if nuovo not in self .profiles :
                                self .profiles .append (nuovo )
                            self .save_profile_config (nuovo )
                            self .current_profile =nuovo 
                            self .update_char_image ()
                            self .save_profiles ()
                            self .profile_input =""
                            self .profile_input_mode =False 
                            self .profile_gender_mode =False 
                            self .state =GAME_STATE_TUTORIAL_PROMPT
                        elif event .key ==pygame .K_m :
                            self .reset_profile_config ()
                            self .config_gender ="M"
                            nuovo =sanitize_profile_name (self .profile_input )
                            if not nuovo :
                                return 
                            if nuovo not in self .profiles :
                                self .profiles .append (nuovo )
                            self .save_profile_config (nuovo )
                            self .current_profile =nuovo 
                            self .update_char_image ()
                            self .save_profiles ()
                            self .profile_input =""
                            self .profile_input_mode =False 
                            self .profile_gender_mode =False 
                            self .state =GAME_STATE_TUTORIAL_PROMPT
                    else :
                        if event .key ==pygame .K_ESCAPE :
                            self .profile_input_mode =False 
                            self .profile_input =""
                        elif event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER )and self .profile_input .strip ():
                            self .profile_gender_mode =True 
                        elif event .key ==pygame .K_BACKSPACE :
                            self .profile_input =self .profile_input [:-1 ]
                        elif event .unicode and event .unicode .isprintable ()and len (self .profile_input )<30 :
                            self .profile_input +=event .unicode 
                    return 
                if event .key ==pygame .K_RETURN :
                    if self .profile_cursor <len (self .profiles ):
                        self .current_profile =self .profiles [self .profile_cursor ]
                        self .load_profile_config (self .current_profile )
                        self .update_char_image ()
                        self ._apply_display_mode ()
                        self .setup_cursor ()
                        self .save_profiles ()
                        self ._go_to_menu ()
                    else :
                        self .profile_input_mode =True 
                        self .profile_input =""
                elif event .key ==pygame .K_ESCAPE :
                    if self .profiles :
                        self ._go_to_menu ()
                    else :
                        self .running =False 
            elif self .state ==GAME_STATE_MENU:
                if event .key ==pygame .K_RETURN :
                    if self .menu_cursor ==0 :
                        self ._propose_initial_level ()
                        self .state =GAME_STATE_OPTIONS_AUTO
                    elif self .menu_cursor ==2 :
                        self .show_challenge_config ()
                    else :
                        self .show_config ()
                elif event .key ==pygame .K_1 :
                    self ._propose_initial_level ()
                    self .state =GAME_STATE_OPTIONS_AUTO
                elif event .key ==pygame .K_2 :
                    self .show_config ()
                elif event .key ==pygame .K_3 :
                    self .show_challenge_config ()
                elif event .key ==pygame .K_o :
                    self .state =GAME_STATE_OPTIONS
                elif event .key ==pygame .K_p :
                    if self .current_profile in self .profiles :
                        self .profile_cursor =self .profiles .index (self .current_profile )
                    else :
                        self .profile_cursor =0 
                    self .state =GAME_STATE_PROFILE_SELECT
                elif event .key ==pygame .K_ESCAPE :
                    self .running =False 
            elif self .state ==GAME_STATE_OPTIONS:
                _ ,_ ,opt_idx =self ._options_layout ()
                if event .key in (pygame .K_1 ,pygame .K_RETURN ):
                    if self .options_cursor ==opt_idx ["progress"]:
                        self .state =GAME_STATE_PROGRESS
                    elif opt_idx ["classifica"]>=0 and self .options_cursor ==opt_idx ["classifica"]:
                        self .show_leaderboard ()
                    elif self .options_cursor ==opt_idx ["schermo"]:
                        self .fullscreen ,self .window_mode =self ._cycle_display_mode (True )
                        self ._apply_display_mode ()
                        self .setup_cursor ()
                        self .save_profile_config ()
                    elif self .options_cursor ==opt_idx ["tutorial"]:
                        self .start_tutorial ()
                    elif self .options_cursor ==opt_idx ["delete"]:
                        self .state =GAME_STATE_CONFIRM_DELETE
                    elif self .options_cursor ==opt_idx ["session_log"]:
                        self ._open_session_log ()
                elif event .key ==pygame .K_2 :
                    self .fullscreen ,self .window_mode =self ._cycle_display_mode (True )
                    self ._apply_display_mode ()
                    self .setup_cursor ()
                    self .save_profile_config ()
                elif event .key ==pygame .K_4 :
                    self .start_tutorial ()
                elif event .key ==pygame .K_5 :
                    self .state =GAME_STATE_CONFIRM_DELETE
                elif event .key ==pygame .K_6 :
                    if opt_idx ["classifica"]>=0 :
                        self .show_leaderboard ()
                elif event .key ==pygame .K_7 :
                    self ._open_session_log ()
                elif event .key in (pygame .K_PLUS ,pygame .K_EQUALS ,pygame .K_KP_PLUS ):
                    if self .options_cursor ==opt_idx ["sfx"]:
                        self .sfx_volume =min (100 ,self .sfx_volume +5 )
                    else :
                        self .music_volume =min (100 ,self .music_volume +5 )
                        pygame .mixer .music .set_volume (self .music_volume /100 )
                    self .save_profile_config ()
                elif event .key in (pygame .K_MINUS ,pygame .K_KP_MINUS ):
                    if self .options_cursor ==opt_idx ["sfx"]:
                        self .sfx_volume =max (0 ,self .sfx_volume -5 )
                    else :
                        self .music_volume =max (0 ,self .music_volume -5 )
                        pygame .mixer .music .set_volume (self .music_volume /100 )
                    self .save_profile_config ()
                elif event .key ==pygame .K_ESCAPE :
                    self .state =GAME_STATE_MENU
            elif self .state ==GAME_STATE_CONFIRM_DELETE:
                if event .key ==pygame .K_s :
                    self .delete_current_profile ()
                elif event .key in (pygame .K_n ,pygame .K_ESCAPE ):
                    self .state =GAME_STATE_OPTIONS
            elif self .state ==GAME_STATE_PROGRESS:
                if event .key ==pygame .K_ESCAPE :
                    self .state =GAME_STATE_OPTIONS
            elif self .state ==GAME_STATE_SESSION_LOG:
                if event .key in (pygame .K_ESCAPE ,pygame .K_RETURN ):
                    self .state =GAME_STATE_OPTIONS
                elif event .key in (pygame .K_UP ,pygame .K_w ,pygame .K_PAGEUP ):
                    self ._session_log_offset =max (0 ,getattr (self ,'_session_log_offset',0 )-1 )
                elif event .key in (pygame .K_DOWN ,pygame .K_s ,pygame .K_PAGEDOWN ):
                    self ._session_log_offset =getattr (self ,'_session_log_offset',0 )+1
            elif self .state ==GAME_STATE_OPTIONS_AUTO:
                if event .key in (pygame .K_UP ,pygame .K_w ):
                    self .options_cursor =(self .options_cursor -1 )%4
                elif event .key in (pygame .K_DOWN ,pygame .K_s ):
                    self .options_cursor =(self .options_cursor +1 )%4
                elif event .key in (pygame .K_PLUS ,pygame .K_EQUALS ,pygame .K_KP_PLUS ):
                    if self .options_cursor ==0 :
                        ops =["moltiplicazione","addizione","sottrazione","divisione"]
                        idx =(ops .index (self .config_story_operation )+1 )%4
                        self .config_story_operation =ops [idx ]
                        self .restore_difficulty_position ()
                        self .restore_initial_level ()
                    elif self .options_cursor ==1 :
                        self .set_difficulty_position (self .difficulty_position +1 )
                        self .set_initial_level (self .initial_level )
                    elif self .options_cursor ==2 :
                        self .set_initial_level (self .initial_level +1 )
                    else :
                        self .auto_timeout =min (99 ,self .auto_timeout +1 )
                    self .save_profile_config ()
                elif event .key in (pygame .K_MINUS ,pygame .K_KP_MINUS ):
                    if self .options_cursor ==0 :
                        ops =["moltiplicazione","addizione","sottrazione","divisione"]
                        idx =(ops .index (self .config_story_operation )-1 )%4
                        self .config_story_operation =ops [idx ]
                        self .restore_difficulty_position ()
                        self .restore_initial_level ()
                    elif self .options_cursor ==1 :
                        self .set_difficulty_position (self .difficulty_position -1 )
                        self .set_initial_level (self .initial_level )
                    elif self .options_cursor ==2 :
                        self .set_initial_level (self .initial_level -1 )
                    else :
                        self .auto_timeout =max (3 ,self .auto_timeout -1 )
                    self .save_profile_config ()
                elif event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                    self .save_profile_config ()
                    self .mode ="auto"
                    self ._start_after_config ()
                elif event .key ==pygame .K_ESCAPE :
                    self .state =GAME_STATE_MENU
            elif self .state ==GAME_STATE_CONFIG_FIXED:
                self .handle_config (event )
            elif self .state ==GAME_STATE_CHALLENGE_CONFIG:
                if event .key in (pygame .K_UP ,pygame .K_w ):
                    self .challenge_cursor =(self .challenge_cursor -1 )%3
                elif event .key in (pygame .K_DOWN ,pygame .K_s ):
                    self .challenge_cursor =(self .challenge_cursor +1 )%3
                elif event .key in (pygame .K_LEFT ,pygame .K_a ,pygame .K_MINUS ,pygame .K_KP_MINUS ):
                    if self .challenge_cursor ==0 :
                        self .cycle_challenge_operation (-1)
                    else :
                        self .cycle_challenge_total (-1)
                elif event .key in (pygame .K_RIGHT ,pygame .K_d ,pygame .K_PLUS ,pygame .K_EQUALS ,pygame .K_KP_PLUS ):
                    if self .challenge_cursor ==0 :
                        self .cycle_challenge_operation (1)
                    else :
                        self .cycle_challenge_total (1)
                elif event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                    self .start_challenge ()
                elif event .key ==pygame .K_ESCAPE :
                    self .state =GAME_STATE_MENU
            elif self .state ==GAME_STATE_CHALLENGE_RESULT:
                if event .key in (pygame .K_s ,pygame .K_RETURN ,pygame .K_KP_ENTER ):
                    self .upload_challenge_result ()
                self ._player_exit_to_menu ()
            elif self .state ==GAME_STATE_LEADERBOARD:
                if event .key in (pygame .K_UP ,pygame .K_w ):
                    self ._leaderboard_scroll (-1 )
                elif event .key in (pygame .K_DOWN ,pygame .K_s ):
                    self ._leaderboard_scroll (1 )
                elif event .key in (pygame .K_PAGEUP ,pygame .K_HOME ):
                    self ._leaderboard_scroll (-10 )
                elif event .key in (pygame .K_PAGEDOWN ,pygame .K_END ):
                    self ._leaderboard_scroll (10 )
                else :
                    self .set_state (GAME_STATE_OPTIONS )
            elif self .state ==GAME_STATE_CONFIG_PLUS:
                plus_cursor_max =5 if self .mode !="auto"else 4
                disabled_idx =0 if self .config_plus_missing_operand else (1 if self .config_plus_inequalities else None )
                step =0 
                if event .key in (pygame .K_UP ,pygame .K_w ):
                    step =-1 
                elif event .key in (pygame .K_DOWN ,pygame .K_s ):
                    step =1 
                if step !=0 :
                    self .config_plus_cursor =(self .config_plus_cursor +step )%plus_cursor_max
                    if self .config_plus_cursor ==disabled_idx :
                        self .config_plus_cursor =(self .config_plus_cursor +step )%plus_cursor_max
                elif event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ,pygame .K_SPACE ):
                    if self .config_plus_cursor ==0 :
                        self .config_plus_missing_operand =not self .config_plus_missing_operand
                        if self .config_plus_missing_operand :
                            self .config_plus_inequalities =False
                        self .save_profile_config ()
                        if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                            self .start_game ()
                    elif self .config_plus_cursor ==1 :
                        if self .config_plus_missing_operand :
                            return 
                        self .config_plus_inequalities =not self .config_plus_inequalities
                        if self .config_plus_inequalities :
                            self .config_plus_missing_operand =False
                        self .save_profile_config ()
                        if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                            self .start_game ()
                    elif self .config_plus_cursor ==2 :
                        self .config_plus_three_operands =not self .config_plus_three_operands
                        self .save_profile_config ()
                        if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                            self .start_game ()
                    elif self .mode !="auto"and self .config_plus_cursor ==3 :
                        self .config_plus_mixed_operations =not self .config_plus_mixed_operations
                        self .save_profile_config ()
                        if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                            self .start_game ()
                    else :
                        self .save_profile_config ()
                        self .start_game ()
                elif event .key ==pygame .K_ESCAPE :
                    self .state =GAME_STATE_OPTIONS_AUTO if self .mode =="auto"else GAME_STATE_CONFIG_FIXED
                    return 
            elif self .state ==GAME_STATE_GAME:
                if self .scene_phase =="dialogue":
                    if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ,pygame .K_SPACE ):
                        self .advance_scene_dialogue ()
                    elif event .key ==pygame .K_ESCAPE :
                        self ._exit_to_menu ()
                    return 
                if self .game_over :
                    if event .key ==pygame .K_r :
                        if self .tutorial_active :
                            self .end_tutorial ()
                        elif self .mode =="challenge":
                            self .end_challenge ()
                        else :
                            self .start_game ()
                        return 
                    elif event .key ==pygame .K_m :
                        if self .tutorial_active :
                            self .end_tutorial ()
                        else :
                            self .save_session ()
                            self ._go_to_menu ()
                        return 
                    elif event .key ==pygame .K_ESCAPE :
                        if self .tutorial_active :
                            self .end_tutorial ()
                        else :
                            self .save_session ()
                            self ._go_to_menu ()
                        return 
                if event .key ==pygame .K_ESCAPE :
                    if self .mode =="challenge":
                        self .save_session ()
                        self .state =GAME_STATE_MENU
                    else :
                        self ._exit_to_menu ()
                elif self .wait_for_enter and event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ):
                    if self .game_over :
                        if self .mode =="challenge":
                            self .end_challenge ()
                            return 
                        self .save_session ()
                        self .state =GAME_STATE_GAME_OVER
                    else :
                        self .new_question ()
                elif self .question_active :
                    if self ._choice_mode_active ():
                        if event .key ==pygame .K_v :
                            self .choice_cursor =0 
                        elif event .key ==pygame .K_f :
                            self .choice_cursor =1 
                        elif event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER )and self .choice_cursor is not None :
                            self .check_answer ()
                    elif event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER )and self .input_utente :
                        self .check_answer ()
                    elif event .key ==pygame .K_BACKSPACE :
                        self .input_utente =self .input_utente [:-1 ]
                    elif event .key in NUMPAD_DIGIT :
                        if len (self .input_utente )<6 :
                            self .input_utente +=str (NUMPAD_DIGIT [event .key ])
                    elif event .key ==pygame .K_KP_MINUS and not self .input_utente :
                        self .input_utente +="-"
                    elif event .unicode =="."and self .operation =="divisione"and not self .integer_result and "."not in self .input_utente and len (self .input_utente )<6 :
                        self .input_utente +="."
                    elif event .unicode .isdigit ()and len (self .input_utente )<6 :
                        self .input_utente +=event .unicode 
                    elif event .unicode =="-"and not self .input_utente :
                        self .input_utente +=event .unicode 
            elif self .state ==GAME_STATE_GAME_OVER:
                if self .tutorial_active :
                    self .end_tutorial ()
                elif event .key ==pygame .K_r :
                    self .start_game ()
                elif event .key ==pygame .K_m :
                    self ._go_to_menu ()
                elif event .key ==pygame .K_ESCAPE :
                    self .running =False 
            elif self .state ==GAME_STATE_CELEBRATION:
                if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ,pygame .K_SPACE ):
                    self .finish_celebration ()
            elif self .state ==GAME_STATE_LEVEL_COMPLETE:
                self ._advance_level_complete ()
            elif self .state ==GAME_STATE_STORY:
                if event .key in (pygame .K_RETURN ,pygame .K_KP_ENTER ,pygame .K_SPACE ):
                    if self .story_phase =="show":
                        if self .story_characters_shown <len (self .story_text_full ):
                            self .story_characters_shown =len (self .story_text_full )
                        elif self .story_object_img is not None and self .story_object_alpha ==0 :
                            self .story_object_alpha =3 
                        else :
                            self .story_fade_speed =3 
                            self .story_phase ="exit"

        if event .type ==pygame .MOUSEBUTTONDOWN :
            mx ,my =self ._scale_to_canvas (*event .pos ) 
            if self .state ==GAME_STATE_CELEBRATION:
                self .finish_celebration ()
                return 
            if self .state ==GAME_STATE_TUTORIAL_PROMPT:
                if getattr (self ,'tutorial_si_rect',None )and self .tutorial_si_rect .collidepoint (mx ,my ):
                    self .start_tutorial ()
                elif getattr (self ,'tutorial_no_rect',None )and self .tutorial_no_rect .collidepoint (mx ,my ):
                    self ._go_to_menu ()
                return 
            if self .state ==GAME_STATE_GAME and self .scene_phase =="dialogue":
                self .advance_scene_dialogue ()
                return 
            if self .state ==GAME_STATE_GAME and self .question_active and self ._choice_mode_active ():
                for i ,crect in enumerate (self .choice_rects ):
                    if crect .collidepoint (mx ,my ):
                        self .choice_cursor =i 
                        self .check_answer ()
                        return 
                return 
            if self .state ==GAME_STATE_LEVEL_COMPLETE:
                self ._advance_level_complete ()
                return 

            if self .state ==GAME_STATE_STORY:
                if self .story_phase =="show":
                    if self .story_characters_shown <len (self .story_text_full ):
                        self .story_characters_shown =len (self .story_text_full )
                    elif self .story_object_img is not None and self .story_object_alpha ==0 :
                        self .story_object_alpha =3 
                    else :
                        self .story_fade_speed =3 
                        self .story_phase ="exit"
            elif self .state ==GAME_STATE_GAME_OVER:
                if self .tutorial_active :
                    self .end_tutorial ()
                    return 
                if hasattr (self ,'gameover_buttons'):
                    if self .gameover_buttons .get ("restart")and self .gameover_buttons ["restart"].collidepoint (mx ,my ):
                        self .player_exit_retry =True 
                        self .player_exit_reset_timeout =False 
                        self .player_exit_start =pygame .time .get_ticks ()
                        self .player_exit_x =112 
                        self .state =GAME_STATE_PLAYER_EXIT 
                        return 
                    if self .gameover_buttons .get ("restart_orig")and self .gameover_buttons ["restart_orig"].collidepoint (mx ,my ):
                        self .player_exit_retry =True 
                        self .player_exit_reset_timeout =True 
                        self .player_exit_start =pygame .time .get_ticks ()
                        self .player_exit_x =112 
                        self .state =GAME_STATE_PLAYER_EXIT 
                        return 
                    if self .gameover_buttons .get ("menu")and self .gameover_buttons ["menu"].collidepoint (mx ,my ):
                        self ._go_to_menu ()
                        return 
            if self .state ==GAME_STATE_MENU:
                for i ,hit in enumerate (getattr (self ,'menu_btn_rects',[ ])):
                    if hit .collidepoint (mx ,my ):
                        if i ==0 :
                            self ._propose_initial_level ()
                            self .state =GAME_STATE_OPTIONS_AUTO
                        elif i ==2 :
                            self .show_challenge_config ()
                        else :
                            self .show_config ()
                        return 
                if (mx -1852 )**2 +(my -67 )**2 <=(33 +15 )**2 :
                    self .state =GAME_STATE_OPTIONS
                    return 
                if getattr (self ,'menu_profile_rect',None )and self .menu_profile_rect .collidepoint (mx ,my ):
                    if self .current_profile in self .profiles :
                        self .profile_cursor =self .profiles .index (self .current_profile )
                    else :
                        self .profile_cursor =0 
                    self .state =GAME_STATE_PROFILE_SELECT
                    return 
                if getattr (self ,'coffee_menu_rect',None )and self .coffee_menu_rect .collidepoint (mx ,my ):
                    try :
                        webbrowser .open ("https://ko-fi.com/thefactor82")
                    except Exception as e :
                        print (f"Warning: unable to open coffee link: {e }")
                if getattr (self ,'menu_exit_rect',None )and self .menu_exit_rect .collidepoint (mx ,my ):
                    self .running =False 
                if getattr (self ,'update_link_rect',None )and self .update_link_rect .collidepoint (mx ,my ):
                    webbrowser .open ("https://github.com/thefactor82/math-wizard/releases")
            elif self .state ==GAME_STATE_PROFILE_SELECT:
                if not self .profile_input_mode :
                    voci =self .profiles +["Nuovo profilo"]
                    for i ,voce in enumerate (voci ):
                        y =255 +i *90 
                        txt =self ._render_cached (self .font_large ,voce ,WHITE )
                        rect =txt .get_rect (midleft =(CANVAS_WIDTH //2 -300 ,y ))
                        if i <len (self .profiles ):
                            thumb =self ._profile_thumb (self ._profile_gender (voce ))
                            rect =rect .union (thumb .get_rect (midright =(CANVAS_WIDTH //2 -330 ,y )))
                        if rect .collidepoint (mx ,my ):
                            if i <len (self .profiles ):
                                self .current_profile =self .profiles [i ]
                                self .load_profile_config (self .profiles [i ])
                                self .update_char_image ()
                                self ._apply_display_mode ()
                                self .setup_cursor ()
                                self .save_profiles ()
                                self ._go_to_menu ()
                            else :
                                self .profile_input_mode =True 
                                self .profile_input =""
                            break 
                elif self .profile_gender_mode :
                    for i ,key in enumerate (("F","M")):
                        sx =CANVAS_WIDTH //2 -465 +i *510 
                        y =555 
                        prof_img =self .char_data [key ]["profile"]
                        img_w ,img_h =prof_img .get_size ()
                        box_h =max (135 ,img_h +30 )
                        box_rect =pygame .Rect (sx ,y ,420 ,box_h )
                        if box_rect .collidepoint (mx ,my ):
                            self .reset_profile_config ()
                            self .config_gender =key 
                            nuovo =sanitize_profile_name (self .profile_input )
                            if not nuovo :
                                return 
                            if nuovo not in self .profiles :
                                self .profiles .append (nuovo )
                            self .save_profile_config (nuovo )
                            self .current_profile =nuovo 
                            self .update_char_image ()
                            self .save_profiles ()
                            self .profile_input =""
                            self .profile_input_mode =False 
                            self .profile_gender_mode =False 
                            self .state =GAME_STATE_TUTORIAL_PROMPT
                            break 
            elif self .state ==GAME_STATE_OPTIONS:
                _ ,_ ,opt_idx =self ._options_layout ()
                for idx ,hit in getattr (self ,'options_btn_rects',[ ]):
                    if hit .collidepoint (mx ,my ):
                        if idx ==opt_idx ["progress"]:
                            self .state =GAME_STATE_PROGRESS
                        elif opt_idx ["classifica"]>=0 and idx ==opt_idx ["classifica"]:
                            self .show_leaderboard ()
                        elif idx ==opt_idx ["schermo"]:
                            self .fullscreen ,self .window_mode =self ._cycle_display_mode (True )
                            self ._apply_display_mode ()
                            self .setup_cursor ()
                            self .save_profile_config ()
                        elif idx ==opt_idx ["tutorial"]:
                            self .start_tutorial ()
                        elif idx ==opt_idx ["delete"]:
                            self .state =GAME_STATE_CONFIRM_DELETE
                        elif idx ==opt_idx ["session_log"]:
                            self ._open_session_log ()
                        return
                if getattr (self ,'opt_mus_minus',None )and self .opt_mus_minus .collidepoint (mx ,my ):
                    self .music_volume =max (0 ,self .music_volume -5 )
                    pygame .mixer .music .set_volume (self .music_volume /100 )
                    self .save_profile_config ()
                    self ._opts_hold =("mus_minus",pygame .time .get_ticks ())
                    self ._opts_last_repeat =0
                    return
                if getattr (self ,'opt_mus_plus',None )and self .opt_mus_plus .collidepoint (mx ,my ):
                    self .music_volume =min (100 ,self .music_volume +5 )
                    pygame .mixer .music .set_volume (self .music_volume /100 )
                    self .save_profile_config ()
                    self ._opts_hold =("mus_plus",pygame .time .get_ticks ())
                    self ._opts_last_repeat =0
                    return 
                if getattr (self ,'opt_sfx_minus',None )and self .opt_sfx_minus .collidepoint (mx ,my ):
                    self .sfx_volume =max (0 ,self .sfx_volume -5 )
                    self .save_profile_config ()
                    self ._opts_hold =("sfx_minus",pygame .time .get_ticks ())
                    self ._opts_last_repeat =0
                    return
                if getattr (self ,'opt_sfx_plus',None )and self .opt_sfx_plus .collidepoint (mx ,my ):
                    self .sfx_volume =min (100 ,self .sfx_volume +5 )
                    self .save_profile_config ()
                    self ._opts_hold =("sfx_plus",pygame .time .get_ticks ())
                    self ._opts_last_repeat =0
                    return
                if getattr (self ,'options_back_rect',None )and self .options_back_rect .collidepoint (mx ,my ):
                    self .state =GAME_STATE_MENU
                    return 
                if self .repo_link_rect and self .repo_link_rect .collidepoint (mx ,my ):
                    webbrowser .open ("https://github.com/thefactor82/math-wizard")
                elif getattr (self ,'coffee_options_rect',None )and self .coffee_options_rect .collidepoint (mx ,my ):
                    webbrowser .open ("https://ko-fi.com/thefactor82")
            elif self .state ==GAME_STATE_CONFIRM_DELETE:
                if getattr (self ,'confirm_yes_rect',None )and self .confirm_yes_rect .collidepoint (mx ,my ):
                    self .delete_current_profile ()
                    return 
                if getattr (self ,'confirm_no_rect',None )and self .confirm_no_rect .collidepoint (mx ,my ):
                    self .state =GAME_STATE_OPTIONS
                    return 
            elif self .state ==GAME_STATE_PROGRESS:
                if getattr (self ,'progress_back_rect',None )and self .progress_back_rect .collidepoint (mx ,my ):
                    self .state =GAME_STATE_OPTIONS
                    return
            elif self .state ==GAME_STATE_SESSION_LOG:
                if event .button ==4 :
                    self ._session_log_offset =max (0 ,getattr (self ,'_session_log_offset',0 )-1 )
                    return
                if event .button ==5 :
                    self ._session_log_offset =getattr (self ,'_session_log_offset',0 )+1
                    return
                if getattr (self ,'session_log_back_rect',None )and self .session_log_back_rect .collidepoint (mx ,my ):
                    self .state =GAME_STATE_OPTIONS
                    return
            elif self .state ==GAME_STATE_OPTIONS_AUTO:
                sx =540
                lw ,vw ,rw =45 ,60 ,45
                # Operazione
                if hasattr (self ,'opzioni_auto_op_buttons')and len (self .opzioni_auto_op_buttons )==4 :
                    ops =["moltiplicazione","addizione","sottrazione","divisione"]
                    for i ,btn in enumerate (self .opzioni_auto_op_buttons ):
                        if btn .collidepoint (mx ,my ):
                            self .options_cursor =0
                            self .config_story_operation =ops [i ]
                            self .restore_difficulty_position ()
                            self .restore_initial_level ()
                            self .save_profile_config ()
                            break
                    # Difficoltà (barra scorrevole)
                if hasattr (self ,'diff_bar_rect'):
                    if hasattr (self ,'diff_left_rect')and self .diff_left_rect .collidepoint (mx ,my ):
                        self .options_cursor =1
                        self .set_difficulty_position (self .difficulty_position -1 )
                        self .set_initial_level (self .initial_level )
                        self .save_profile_config ()
                    elif hasattr (self ,'diff_right_rect')and self .diff_right_rect .collidepoint (mx ,my ):
                        self .options_cursor =1
                        self .set_difficulty_position (self .difficulty_position +1 )
                        self .set_initial_level (self .initial_level )
                        self .save_profile_config ()
                    elif self .diff_bar_rect .collidepoint (mx ,my ):
                        self .options_cursor =1
                        self .dragging_difficulty =True
                        self ._update_difficulty_from_mouse (mx )
                    elif hasattr (self ,'diff_indicator_rect')and self .diff_indicator_rect and self .diff_indicator_rect .collidepoint (mx ,my ):
                        self .options_cursor =1
                        self .dragging_difficulty =True
                # Livello iniziale
                if sx -3 <=mx <=sx +lw +vw +rw +3 and 477 <=my <=534 :
                    self .options_cursor =2
                    if mx <sx +lw :
                        self .set_initial_level (self .initial_level -1 )
                        self ._opts_hold =("initial_level_minus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    elif mx >=sx +lw +vw :
                        self .set_initial_level (self .initial_level +1 )
                        self ._opts_hold =("initial_level_plus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    self .save_profile_config ()
                # Timeout
                if sx -3 <=mx <=sx +lw +vw +rw +3 and 587 <=my <=644 :
                    self .options_cursor =3
                    if mx <sx +lw :
                        self .auto_timeout =max (3 ,self .auto_timeout -1 )
                        self ._opts_hold =("auto_timeout_minus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    elif mx >=sx +lw +vw :
                        self .auto_timeout =min (99 ,self .auto_timeout +1 )
                        self ._opts_hold =("auto_timeout_plus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    self .save_profile_config ()
                # Riduzione timeout
                if getattr (self ,'story_timeout_reduction_rect',None )and self .story_timeout_reduction_rect .collidepoint (mx ,my ):
                    self .story_timeout_reduction =not getattr (self ,'story_timeout_reduction',True )
                    self .save_profile_config ()
                    return
                            # CONFERMA
                if getattr (self ,'auto_confirm_rect',None )and self .auto_confirm_rect .inflate (6 ,6 ).collidepoint (mx ,my ):
                    self .save_profile_config ()
                    self .mode ="auto"
                    self ._start_after_config ()
            elif self .state ==GAME_STATE_CONFIG_FIXED:
                try :
                    self .handle_config (event )
                except Exception as e :
                    print (f"config mouse error: {e }")
                    import traceback 
                    traceback .print_exc ()
            elif self .state ==GAME_STATE_CHALLENGE_CONFIG:
                if getattr (self ,'challenge_op_buttons',None ):
                    ops =["moltiplicazione","addizione","sottrazione","divisione"]
                    for i ,btn in enumerate (self .challenge_op_buttons ):
                        if btn .collidepoint (mx ,my ):
                            self .challenge_cursor =0 
                            self .challenge_operation =ops [i ]
                            return 
                if getattr (self ,'challenge_total_buttons',None ):
                    opts =list (CHALLENGE_TOTAL_OPTIONS )
                    for i ,btn in enumerate (self .challenge_total_buttons ):
                        if btn .collidepoint (mx ,my ):
                            self .challenge_cursor =1 
                            self .challenge_total =opts [i ]
                            return 
                if getattr (self ,'challenge_confirm_rect',None )and self .challenge_confirm_rect .collidepoint (mx ,my ):
                    self .start_challenge ()
                    return 
            elif self .state ==GAME_STATE_CHALLENGE_RESULT:
                if getattr (self ,'challenge_yes_rect',None )and self .challenge_yes_rect .collidepoint (mx ,my ):
                    self .upload_challenge_result ()
                    self ._player_exit_to_menu ()
                    return
                if getattr (self ,'challenge_no_rect',None )and self .challenge_no_rect .collidepoint (mx ,my ):
                    self ._player_exit_to_menu ()
                    return
            elif self .state ==GAME_STATE_LEADERBOARD:
                if getattr (event ,'button',None )==4 :
                    self ._leaderboard_scroll (-1 )
                    return
                if getattr (event ,'button',None )==5 :
                    self ._leaderboard_scroll (1 )
                    return
                for operation ,rect in (getattr (self ,'leaderboard_op_rects',None )or []):
                    if rect .collidepoint (mx ,my ):
                        self ._leaderboard_pick_operation (operation )
                        return
                if getattr (self ,'leaderboard_50_rect',None )and self .leaderboard_50_rect .collidepoint (mx ,my ):
                    self .show_leaderboard (total =50 )
                    return
                if getattr (self ,'leaderboard_100_rect',None )and self .leaderboard_100_rect .collidepoint (mx ,my ):
                    self .show_leaderboard (total =100 )
                    return
                if getattr (self ,'leaderboard_back_rect',None )and self .leaderboard_back_rect .collidepoint (mx ,my ):
                    self .set_state (GAME_STATE_OPTIONS )
                    return
            elif self .state ==GAME_STATE_CONFIG_PLUS:
                if getattr (self ,'plus_toggle_rect',None )and self .plus_toggle_rect .collidepoint (mx ,my ):
                    self .config_plus_cursor =0
                    self .config_plus_missing_operand =not self .config_plus_missing_operand
                    if self .config_plus_missing_operand :
                        self .config_plus_inequalities =False
                    self .save_profile_config ()
                    return
                if getattr (self ,'plus_toggle_rect_ineq',None )and self .plus_toggle_rect_ineq .collidepoint (mx ,my ):
                    if self .config_plus_missing_operand :
                        return
                    self .config_plus_cursor =1
                    self .config_plus_inequalities =not self .config_plus_inequalities
                    if self .config_plus_inequalities :
                        self .config_plus_missing_operand =False
                    self .save_profile_config ()
                    return
                if getattr (self ,'plus_toggle_rect3',None )and self .plus_toggle_rect3 .collidepoint (mx ,my ):
                    self .config_plus_cursor =2
                    self .config_plus_three_operands =not self .config_plus_three_operands
                    self .save_profile_config ()
                    return
                if getattr (self ,'plus_toggle_rect_mixed',None )and self .plus_toggle_rect_mixed .collidepoint (mx ,my ):
                    self .config_plus_cursor =3
                    self .config_plus_mixed_operations =not self .config_plus_mixed_operations
                    self .save_profile_config ()
                    return
                if self .config_plus_mixed_operations and getattr (self ,'plus_mixed_op_rects',None ):
                    for op ,op_rect in self .plus_mixed_op_rects .items ():
                        if op !=self .config_operation and op_rect .collidepoint (mx ,my ):
                            self .config_plus_cursor =3
                            self .config_plus_mixed_ops [op ]=not self .config_plus_mixed_ops .get (op )
                            self .save_profile_config ()
                            return
                if self .config_plus_three_operands :
                    pool_c =self .config .get ("pool_c")
                    if pool_c is not None :
                        multiplication =self .config_operation =="moltiplicazione"
                        items =20
                        cols_u =10
                        subrows =(items +cols_u -1 )//cols_u
                        cell_w ,cell_h =115 ,45
                        gap =10
                        grid_x =540
                        y_pool_c =425 if self .mode !="auto"else 590
                        for sr in range (subrows ):
                            sy =y_pool_c +sr *(cell_h +gap )
                            for c in range (cols_u ):
                                idx =sr *cols_u +c
                                if idx >=items :
                                    break
                                sx =grid_x +c *(cell_w +gap )
                                if sx -3 <=mx <=sx +cell_w +3 and sy -3 <=my <=sy +cell_h +3 :
                                    if multiplication :
                                        if not (pool_c [idx ]and sum (pool_c )==1 ):
                                            pool_c [idx ]=not pool_c [idx ]
                                    else :
                                        start =idx *10
                                        if not (any (pool_c [start :start +10 ])and sum (pool_c )==10 ):
                                            new_state =not any (pool_c [start :start +10 ])
                                            for i in range (start ,start +10 ):
                                                pool_c [i ]=new_state
                                    self .save_profile_config ()
                                    return
                if CANVAS_WIDTH //2 -165 <=mx <=CANVAS_WIDTH //2 +165 and 717 <=my <=786 :
                    self .save_profile_config ()
                    self .start_game ()
        if event .type ==pygame .MOUSEMOTION and self .dragging_difficulty :
            mx ,my =self ._scale_to_canvas (*event .pos )
            if self .state ==GAME_STATE_OPTIONS_AUTO:
                self ._update_difficulty_from_mouse (mx )
        if event .type ==pygame .MOUSEBUTTONUP :
            self .dragging_difficulty =False
            if getattr (self ,'_opts_hold',None ):
                self ._opts_hold =None 

    def handle_config (self ,event ):
        ops =["moltiplicazione","addizione","sottrazione","divisione"]
        op_idx =ops .index (self .config_operation )
        addition =self .config_operation =="addizione"
        subtraction =self .config_operation =="sottrazione"
        division =self .config_operation =="divisione"
        multiplication =self .config_operation =="moltiplicazione"
        cols_u =10
        pool_items =20

        def row_y (r ):
            base =[225 ,315 ,435 ,555 ,630 ,705 ,780 ,855 ,900 ]
            cell_h ,gap =45 ,10
            subrows_pool =(pool_items +9 )//10
            pool_extra =max (0 ,(subrows_pool -2 ))*(cell_h +gap )
            offset =0 
            if r >=2 :
                offset +=pool_extra 
            if r >=3 :
                offset +=pool_extra 
            return base [r ]+offset 

        def pool_ncols ():
            return (pool_items ,cols_u )

        def pool_rows ():
            items ,cols =pool_ncols ()
            return (items +cols -1 )//cols 

        def pool_index (subrow ,col ):
            items ,cols =pool_ncols ()
            idx =subrow *cols +col 
            return idx if idx <items else -1 

        def max_col_for_row (r ):
            if r in (1 ,2 ):
                return cols_u -1 
            if r ==3 :
                return 1
            return 0 

        def skip_sum (r ,step ):
            target =r +step 
            if target <=0 or target >=8 :
                return r 
            def has_content (row ):
                if row in (1 ,2 ):
                    return True 
                if row ==3 and not multiplication :
                    return True 
                if row ==4 and (addition or subtraction or division ):
                    return True 
                if row >=5 :
                    return True 
                return False 
            if has_content (target ):
                return target 
            nxt =target +step 
            while 0<nxt <8 and not has_content (nxt ):
                nxt +=step 
            if 0<nxt <8 and has_content (nxt ):
                return nxt 
            return r 

        if event .type ==pygame .MOUSEBUTTONDOWN :
            mx ,my =self ._scale_to_canvas (*event .pos ) 

            # Row 8: CONFERMA
            y8 =row_y (8 )
            if CANVAS_WIDTH //2 -165 <=mx <=CANVAS_WIDTH //2 +165 and y8 <=my <=y8 +69 :
                self .save_profile_config ()
                self .mode ="fixed"
                self ._start_after_config ()
                return 

                # Row 0: operation selector
            y0 =row_y (0 )
            if y0 -3 <=my <=y0 +54 :
                grid_w =10 *115 +9 *10 
                btn_w =290 
                btn_step =(grid_w -btn_w )//3 
                for i in range (4 ):
                    sx =540 +i *btn_step 
                    if sx <=mx <=sx +btn_w :
                        self .config_operation =ops [i ]
                        self .config =self .config_by_operation [self .config_operation ]
                        self .config_cursor_row =0 
                        self .config_cursor_col =0 
                        self .config_cursor_subrow =0 
                        return 

                        # Row 1 and 2: pool grid
            for ri in range (2 ):
                r =1 +ri 
                y_base =row_y (r )
                subrows =(pool_items +cols_u -1 )//cols_u 
                cell_w ,cell_h =115 ,45 
                gap =10 
                grid_x =540 
                for sr in range (subrows ):
                    sy =y_base +sr *(cell_h +gap )
                    for c in range (cols_u ):
                        idx =sr *cols_u +c 
                        if idx >=pool_items :
                            break 
                        sx =grid_x +c *(cell_w +gap )
                        if sx -3 <=mx <=sx +cell_w +3 and sy -3 <=my <=sy +cell_h +3 :
                            self .config_cursor_row =r 
                            self .config_cursor_col =c 
                            self .config_cursor_subrow =sr 
                            pool =self .config ["pool_a"]if r ==1 else self .config ["pool_b"]
                            if multiplication :
                                if not (pool [idx ]and sum (pool )==1 ):
                                    pool [idx ]=not pool [idx ]
                            else :
                                start =idx *10
                                if not (any (pool [start :start +10 ])and sum (pool )==10 ):
                                    new_state =not any (pool [start :start +10 ])
                                    for i in range (start ,start +10 ):
                                        pool [i ]=new_state 
                            return 

                            # Row 3: Risultato Minimo + Risultato Massimo (all operations)
            y3 =row_y (3 )
            lw ,vw ,rw =45 ,60 ,45 
            if y3 -3 <=my <=y3 +54 :
                sx_min =540
                if sx_min -3 <=mx <=sx_min +lw +vw +rw +3 :
                    self .config_cursor_row =3 
                    self .config_cursor_col =0 
                    if mx <sx_min +lw :
                        self .config ["risultato_minimo"]=max (-99 ,self .config ["risultato_minimo"]-1 )
                        self ._opts_hold =("risultato_minimo_minus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    elif mx >=sx_min +lw +vw :
                        self .config ["risultato_minimo"]=min (199 ,self .config ["risultato_minimo"]+1 )
                        self ._opts_hold =("risultato_minimo_plus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    self .save_profile_config ()
                    return 
                sx_max =1400
                if sx_max -3 <=mx <=sx_max +lw +vw +rw +3 :
                    self .config_cursor_row =3 
                    self .config_cursor_col =1 
                    if mx <sx_max +lw :
                        self .config ["risultato_massimo"]=max (0 ,self .config ["risultato_massimo"]-1 )
                        self ._opts_hold =("risultato_massimo_minus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    elif mx >=sx_max +lw +vw :
                        self .config ["risultato_massimo"]=min (199 ,self .config ["risultato_massimo"]+1 )
                        self ._opts_hold =("risultato_massimo_plus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    self .save_profile_config ()
                    return 

                    # Row 4: Prestito / Risultato intero / Riporto
            y4 =row_y (4 )
            if y4 -3 <=my <=y4 +54 :
                if subtraction :
                    lw ,vw ,rw =45 ,60 ,45
                    px =540
                    if px -3 <=mx <=px +lw +vw +rw +3 :
                        self .config_cursor_row =4 
                        self .config_cursor_col =0 
                        if mx <px +lw :
                            self .config ["prestito"]=max (0 ,self .config ["prestito"]-5 )
                            self ._opts_hold =("prestito_minus",pygame .time .get_ticks ())
                            self ._opts_last_repeat =0
                        elif mx >=px +lw +vw :
                            self .config ["prestito"]=min (100 ,self .config ["prestito"]+5 )
                            self ._opts_hold =("prestito_plus",pygame .time .get_ticks ())
                            self ._opts_last_repeat =0
                        self .save_profile_config ()
                        return 
                elif division :
                    pass
                elif addition :
                    lw ,vw ,rw =45 ,60 ,45
                    rx =540
                    if rx -3 <=mx <=rx +lw +vw +rw +3 :
                        self .config_cursor_row =4 
                        self .config_cursor_col =0 
                        if mx <rx +lw :
                            self .config ["riporto"]=max (0 ,self .config ["riporto"]-5 )
                            self ._opts_hold =("riporto_minus",pygame .time .get_ticks ())
                            self ._opts_last_repeat =0
                        elif mx >=rx +lw +vw :
                            self .config ["riporto"]=min (100 ,self .config ["riporto"]+5 )
                            self ._opts_hold =("riporto_plus",pygame .time .get_ticks ())
                            self ._opts_last_repeat =0
                        self .save_profile_config ()
                        return 

                        # Row 5: domande
            y5 =row_y (5 )
            if y5 -3 <=my <=y5 +54 :
                lw =45
                if 540 -3 <=mx <=540 +150 +3 :
                    self .config_cursor_row =5
                    self .config_cursor_col =0
                    if mx <540 +lw :
                        self .config ["domande"]=max (1 ,self .config ["domande"]-1 )
                        self ._opts_hold =("domande_minus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    elif mx >=540 +lw +60 :
                        self .config ["domande"]=min (99 ,self .config ["domande"]+1 )
                        self ._opts_hold =("domande_plus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    self .save_profile_config ()
                    return

                    # Row 6: swap
            y6 =row_y (6 )
            if y6 -6 <=my <=y6 +60 :
                if 537 <=mx <=822 and not subtraction and not division :
                    self .config_cursor_row =6
                    self .config_cursor_col =0
                    self .config ["swap"]=not self .config ["swap"]
                    return

                    # Row 7: timeout
            y7 =row_y (7 )
            if y7 -3 <=my <=y7 +54 :
                lw =45 
                if 540 -3 <=mx <=540 +150 +3 :
                    self .config_cursor_row =7 
                    self .config_cursor_col =0 
                    if mx <540 +lw :
                        self .config ["timeout"]=max (3 ,self .config ["timeout"]-1 )
                        self ._opts_hold =("timeout_minus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    elif mx >=540 +lw +60 :
                        self .config ["timeout"]=min (99 ,self .config ["timeout"]+1 )
                        self ._opts_hold =("timeout_plus",pygame .time .get_ticks ())
                        self ._opts_last_repeat =0
                    self .save_profile_config ()
                    return 

            return 

        if event .key ==pygame .K_ESCAPE :
            self .state =GAME_STATE_MENU
            return 
        if event .key ==pygame .K_RETURN :
            self .save_profile_config ()
            self .mode ="fixed"
            self ._start_after_config ()
            return 

        row =self .config_cursor_row 
        col =self .config_cursor_col 
        sub =self .config_cursor_subrow 

        if event .key ==pygame .K_UP :
            if row in (1 ,2 ):
                if sub >0 :
                    sub -=1 
                else :
                    row =skip_sum (max (0 ,row -1 ),-1 )
            else :
                row =skip_sum (max (0 ,row -1 ),-1 )
            self .config_cursor_col =min (col ,max_col_for_row (row ))
        elif event .key ==pygame .K_DOWN :
            if row in (1 ,2 ):
                if sub <pool_rows ()-1 :
                    idx =pool_index (sub +1 ,col )
                    if idx >=0 :
                        sub +=1 
                    else :
                        row =skip_sum (min (8 ,row +1 ),1 )
                else :
                    row =skip_sum (min (8 ,row +1 ),1 )
            else :
                row =skip_sum (min (8 ,row +1 ),1 )
            self .config_cursor_col =min (col ,max_col_for_row (row ))
        elif event .key ==pygame .K_LEFT :
            if row ==0 :
                self .config_operation =ops [(op_idx -1 )%4 ]
                self .config =self .config_by_operation [self .config_operation ]
            elif row in (1 ,2 ):
                if col >0 :
                    col -=1 
                else :
                    col =max_col_for_row (row )
            else :
                self .config_cursor_col =max (0 ,col -1 )
        elif event .key ==pygame .K_RIGHT :
            if row ==0 :
                self .config_operation =ops [(op_idx +1 )%4 ]
                self .config =self .config_by_operation [self .config_operation ]
            elif row in (1 ,2 ):
                if col <cols_u -1 :
                    idx =pool_index (sub ,col +1 )
                    if idx >=0 :
                        col +=1 
            else :
                self .config_cursor_col =min (max_col_for_row (row ),col +1 )
        elif event .key ==pygame .K_SPACE :
            if row ==0 :
                self .config_operation =ops [(op_idx +1 )%4 ]
                self .config =self .config_by_operation [self .config_operation ]
            elif row in (1 ,2 ):
                pool =self .config ["pool_a"]if row ==1 else self .config ["pool_b"]
                idx =pool_index (sub ,col )
                if idx >=0 :
                    if multiplication :
                        if not (pool [idx ]and sum (pool )==1 ):
                            pool [idx ]=not pool [idx ]
                    else :
                        start =idx *10
                        if not (any (pool [start :start +10 ])and sum (pool )==10 ):
                            new_state =not any (pool [start :start +10 ])
                            for i in range (start ,start +10 ):
                                pool [i ]=new_state 
            elif row ==6 and not subtraction and not division :
                self .config ["swap"]=not self .config ["swap"]
        elif event .key in (pygame .K_PLUS ,pygame .K_EQUALS ,pygame .K_KP_PLUS ):
            if row ==3 and col ==0 :
                self .config ["risultato_minimo"]=min (199 ,self .config ["risultato_minimo"]+1 )
            elif row ==3 and col ==1 :
                self .config ["risultato_massimo"]=min (199 ,self .config ["risultato_massimo"]+1 )
            elif row ==4 and addition :
                self .config ["riporto"]=min (100 ,self .config ["riporto"]+5 )
            elif row ==4 and subtraction and col ==0 :
                self .config ["prestito"]=min (100 ,self .config ["prestito"]+5 )
            elif row ==5 :
                self .config ["domande"]=min (99 ,self .config ["domande"]+1 )
            elif row ==7 :
                self .config ["timeout"]=min (99 ,self .config ["timeout"]+1 )
        elif event .key in (pygame .K_MINUS ,pygame .K_KP_MINUS ):
            if row ==3 and col ==0 :
                self .config ["risultato_minimo"]=max (-99 ,self .config ["risultato_minimo"]-1 )
            elif row ==3 and col ==1 :
                self .config ["risultato_massimo"]=max (0 ,self .config ["risultato_massimo"]-1 )
            elif row ==4 and addition :
                self .config ["riporto"]=max (0 ,self .config ["riporto"]-5 )
            elif row ==4 and subtraction and col ==0 :
                self .config ["prestito"]=max (0 ,self .config ["prestito"]-5 )
            elif row ==5 :
                self .config ["domande"]=max (1 ,self .config ["domande"]-1 )
            elif row ==7 :
                self .config ["timeout"]=max (3 ,self .config ["timeout"]-1 )

        self .config_cursor_row =row 
        self .config_cursor_col =col 
        self .config_cursor_subrow =sub 

    def check_answer (self ):
        if not self .question_active :
            return 

        elapsed_time =min ((pygame .time .get_ticks ()-self .question_start )/1000.0 ,self .timeout_limit )
        self .answer_times .append (elapsed_time )
        if self .boss_active and self .boss_phase =="fight":
            self .boss_times .append (elapsed_time )
        else :
            self .monster_times .append (elapsed_time )

        level =0 if self .mode in ("fixed","challenge")else self .level 
        self .stats .setdefault (level ,{"corrette":0 ,"sbagliate":0 ,"tempi":[]})

        three_now =self ._plus_three_active ()
        mixed_three =three_now and self ._mixed_active ()
        if self ._choice_mode_active ():
            options =self ._choice_options ()
            risposta =None 
            if self .choice_cursor is not None and 0 <=self .choice_cursor <len (options ):
                risposta =bool (options [self .choice_cursor ][1 ])
            text_value ="" if risposta is None else ("Vero"if risposta else "Falso")
            corretto =risposta is not None and risposta ==bool (self .expected_choice )
        else :
            text_value =self .input_utente .strip ()
            risposta =None 
            try :
                if "."in text_value :
                    risposta =float (text_value )
                else :
                    risposta =int (text_value )
            except ValueError :
                risposta =None 

            zero_ops =(self .op1 ,self .op2 )if mixed_three else (self .operation ,)
            zero_mult =getattr (self ,'missing_operand',None )in ("a","b","c")and "moltiplicazione"in zero_ops and ((three_now and (self .a ==0 or self .b ==0 or self .c ==0 ))or (not three_now and (self .a ==0 or self .b ==0 )))
            if zero_mult and text_value != "":
                corretto =True 
            else :
                corretto =risposta is not None and is_answer_correct (risposta ,self .expected_result )

        if corretto :
            self .is_correct =True 
            if self .tutorial_active :
                self ._tutorial_passed =True 
            self .stats [level ]["corrette"]+=1 
            self .play_sfx ("zap")
            if self .boss_active and self .boss_phase =="fight":
                self .boss_hit =True 
                self .boss_hit_start =pygame .time .get_ticks ()
                self .zap_timer =12 
            else :
                self .monster_hit =True 
                self .monster_fade_start =pygame .time .get_ticks ()
                self .monster_img =self .monster_hit_img 
                self .zap_timer =12 
        else :
            self .is_correct =False 
            self ._no_queue_next =True 
            self .stats [level ]["sbagliate"]+=1 
            self .play_sfx ("hit")
            if mixed_three :
                self .wrong_questions .append ((self .a ,self .b ,self .c ,self .op1 ,self .op2 ,text_value ,self .expected_result ))
            elif self ._plus_three_active ():
                self .wrong_questions .append ((self .a ,self .b ,self .c ,self .operation ,text_value ,self .expected_result ))
            else :
                self .wrong_questions .append ((self .a ,self .b ,None ,self .operation ,text_value ,self .expected_result ))
            self .lives -=1 
            if self .boss_active and self .boss_phase =="fight":
                self .boss_total_questions +=1 
            self .monster_hit =True 
            self .monster_fade_start =pygame .time .get_ticks ()
            self .monster_img =self .monster_hit_img 
            self .zap_timer =12 
            self .zap_reverse =True 
            self .player_hit =True 
            self .current_block .clear ()
            entry =(self .a ,self .b ,self .c )if self ._plus_three_active ()else (self .a ,self .b )
            for _ in range (3 ):
                self .reinforcement_queue .append (entry )
            self .hit_timer =12 

        if self .lives <=0 :
            self .game_over =True 

        if self .is_correct :
            self .consecutive_correct +=1 
            if self .consecutive_correct >=25 and self .lives <WIZARD_LIVES and not self .game_over and not (self .boss_active and self .boss_phase =="fight"):
                self .lives +=1 
                self .consecutive_correct =0 
                self .heart_reward_active =True 
                self .heart_reward_start =pygame .time .get_ticks ()
            elif self .consecutive_correct >=25 :
                self .consecutive_correct =0 
        else :
            self .consecutive_correct =0 

        self .current_block .append ((self .is_correct ,elapsed_time ))
        self .stats [level ]["tempi"].append (elapsed_time )
        self .question_active =False 
        self .feedback =self .is_correct 
        self .feedback_timer =pygame .time .get_ticks ()
        if self .boss_active and self .boss_phase =="fight":
            self .boss_pause_start =pygame .time .get_ticks ()
        if not self .is_correct :
            self .wait_for_enter =True 

    def handle_timeout (self ):
        if self .timeout_handled :
            return 
        self .timeout_handled =True 
        self .play_sfx ("hit")
        elapsed_time =self .timeout_limit 
        self .answer_times .append (elapsed_time )
        if self .boss_active and self .boss_phase =="fight":
            self .boss_times .append (elapsed_time )
        else :
            self .monster_times .append (elapsed_time )
        level =0 if self .mode in ("fixed","challenge")else self .level 
        self .stats .setdefault (level ,{"corrette":0 ,"sbagliate":0 ,"tempi":[]})
        self .stats [level ]["sbagliate"]+=1 
        self .stats [level ]["tempi"].append (elapsed_time )
        if self ._plus_three_active ()and self ._mixed_active ():
            self .wrong_questions .append ((self .a ,self .b ,self .c ,self .op1 ,self .op2 ,None ,self .expected_result ))
        elif self ._plus_three_active ():
            self .wrong_questions .append ((self .a ,self .b ,self .c ,self .operation ,None ,self .expected_result ))
        else :
            self .wrong_questions .append ((self .a ,self .b ,None ,self .operation ,None ,self .expected_result ))
        self .lives -=1 
        self .current_block .clear ()
        entry =(self .a ,self .b ,self .c )if self ._plus_three_active ()else (self .a ,self .b )
        for _ in range (3 ):
            self .reinforcement_queue .append (entry )
        self .is_correct =False 
        self .question_active =False 
        self .feedback =False 
        self .feedback_timer =pygame .time .get_ticks ()
        if self .boss_active and self .boss_phase =="fight":
            self .boss_pause_start =pygame .time .get_ticks ()
        self .wait_for_enter =True 
        self ._no_queue_next =True 
        self .monster_hit =True 
        self .monster_fade_start =pygame .time .get_ticks ()
        self .monster_img =self .monster_hit_img 
        self .zap_timer =12 
        self .zap_reverse =True 
        self .player_hit =True 
        self .hit_timer =12 
        self .consecutive_correct =0 
        if self .boss_active and self .boss_phase =="fight":
            self .lives =0 
            self .game_over =True 
        elif self .lives <=0 :
            self .game_over =True 

    def update (self ):
        now_ms =pygame .time .get_ticks ()
        self ._dt =max (0.0 ,min ((now_ms -self ._last_update_ms )/1000.0 ,0.1 ))
        self ._last_update_ms =now_ms 
        if hasattr (self ,'music_fade_start')and self .music_fade_start is not None :
            fade_elapsed =pygame .time .get_ticks ()-self .music_fade_start
            vol =min (1.0 ,fade_elapsed /2000.0 )*self .music_volume /100
            pygame .mixer .music .set_volume (vol )
            if fade_elapsed >=2000 :
                self .music_fade_start =None
        if self .music_crossfade_target is not None :
            elapsed =pygame .time .get_ticks ()-self .music_crossfade_start
            half =self .music_crossfade_dur //2
            if elapsed <half :
                vol =self .music_volume *(1.0 -elapsed /half )/100
                pygame .mixer .music .set_volume (max (0 ,vol ))
            elif elapsed <self .music_crossfade_dur :
                if not getattr (self ,'_crossfade_swapped',False ):
                    target =self .music_crossfade_target
                    try :
                        pygame .mixer .music .load (self .music_files [target ])
                        pygame .mixer .music .play (1 if target =="level"else -1 )
                    except pygame .error :
                        pass
                    self .current_music =target
                    self ._music_start_tick =pygame .time .get_ticks ()
                    self ._crossfade_swapped =True
                fade_in =elapsed -half
                vol =self .music_volume *(fade_in /half )/100
                pygame .mixer .music .set_volume (min (self .music_volume /100 ,vol ))
            else :
                pygame .mixer .music .set_volume (self .music_volume /100 )
                self .music_crossfade_target =None
                self ._crossfade_swapped =False
        if self .current_music =="level"and self .music_crossfade_target is None and self .level_tracks and not pygame .mixer .music .get_busy ():
            candidates =[i for i in range (len (self .level_tracks ))if i !=self ._last_level_track_idx ]
            idx =random .choice (candidates )if candidates else random .randrange (len (self .level_tracks ))
            self ._last_level_track_idx =idx
            self .music_files ["level"]=self .level_tracks [idx]
            try :
                pygame .mixer .music .load (self .music_files ["level"])
                pygame .mixer .music .play (1 )
                pygame .mixer .music .set_volume (self .music_volume /100 )
            except pygame .error :
                pass
            self ._music_start_tick =pygame .time .get_ticks ()
        if getattr (self ,'_opts_hold',None )and self .state in (GAME_STATE_OPTIONS,GAME_STATE_OPTIONS_AUTO,GAME_STATE_CONFIG_FIXED):
            action ,start =self ._opts_hold
            now =pygame .time .get_ticks ()
            if now -start >=400 :
                if not hasattr (self ,'_opts_last_repeat'):
                    self ._opts_last_repeat =0
                if now -self ._opts_last_repeat >=100 :
                    self ._opts_last_repeat =now
                    self ._apply_hold_action (action )
        if self .current_music =="level"and self .state not in (GAME_STATE_GAME,GAME_STATE_STORY,GAME_STATE_PLAYER_EXIT,GAME_STATE_LEVEL_COMPLETE,GAME_STATE_LOADING,GAME_STATE_GAME_OVER,GAME_STATE_LEVEL_COMPLETE)and self .music_crossfade_target is None :
            self .switch_music ("background")
        if self .zap_timer >0 :
            self .zap_timer -=1 
            if self .zap_timer ==0 :
                self .zap_reverse =False 
        if self .hit_timer >0 :
            self .hit_timer -=1 
        if self .state ==GAME_STATE_SPLASH:
            elapsed =pygame .time .get_ticks ()-self .splash_start 
            if (self .splash_skip and elapsed >=500 )or elapsed >=5000 :
                self .logo =None
                self .state =GAME_STATE_PROFILE_SELECT
                if self .music_loaded and not pygame .mixer .music .get_busy ():
                    pygame .mixer .music .set_volume (0 )
                    pygame .mixer .music .play (-1 )
                    self .music_fade_start =pygame .time .get_ticks ()
                    self ._music_start_tick =pygame .time .get_ticks ()
            return 
        if self .state ==GAME_STATE_GAME_OVER:
            return 
        if self .state ==GAME_STATE_CELEBRATION:
            self .update_celebration ()
            return 
        if self .state ==GAME_STATE_PLAYER_EXIT:
            elapsed =pygame .time .get_ticks ()-self .player_exit_start 
            if elapsed >=4000 :
                if self .player_exit_to_menu :
                    self .player_exit_to_menu =False
                    self .state =GAME_STATE_MENU
                    return 
                if self .tutorial_active :
                    self .save_session ()
                    self .state =GAME_STATE_LEVEL_COMPLETE
                    return 
                if self .player_exit_retry :
                    self .player_exit_retry =False 
                    self .lives =WIZARD_LIVES 
                    self .game_over =False 
                    self .is_correct =0 
                    self .stats ={}
                    if self .player_exit_reset_timeout or self .mode !="auto":
                        self .timeout_limit =self .auto_timeout if self .mode =="auto"else self .config ["timeout"]
                    self .player_exit_reset_timeout =False 
                    self .boss_phase =None 
                    self .boss_hit =False 
                    self .boss_progress =0.0 
                    self .boss_questions_asked =0 
                    self .boss_total_questions =10 
                    self .boss_timeout =60 
                    self .boss_paused_ms =0 
                    self .boss_pause_start =0 
                    self .player_hit =False 
                    self .hit_timer =0 
                    self .player_shake =False 
                    self .zap_timer =0 
                    self .zap_reverse =False 
                    self .monster_hit =False 
                    self .state =GAME_STATE_GAME
                    self .start_level ()
                elif self .mode =="auto"and self .return_to_game :
                    self .return_to_game =False 
                    if self .story_entries :
                        self .story_idx +=1 
                        self .show_story ()
                    else :
                        self .start_level ()
                else :
                    self .state =GAME_STATE_GAME_OVER
            return 
        if self .state ==GAME_STATE_LOADING:
            if pygame .time .get_ticks ()-self .loading_start >=4000 :
                if getattr (self ,'loading_training',False ):
                    self .loading_training =False
                    self .state =GAME_STATE_GAME
                    self .start_level ()
                else :
                    skip_to =story_level_index_for_initial_level (self .story_entries ,self .initial_level )
                    self .story_idx =skip_to
                    self .story_fade_alpha =255
                    self .show_story ()
            return
        if self .state ==GAME_STATE_LEVEL_COMPLETE:
            return 
        if self .state ==GAME_STATE_STORY:
            if self .story_phase =="enter":
                self .story_fade_alpha =max (0.0 ,self .story_fade_alpha -self .story_fade_speed *60.0 *self ._dt )
                if self .story_fade_alpha <=0 :
                    if self .story_is_level :
                        self .story_is_level =False 
                        self .state =GAME_STATE_GAME
                        self .start_level ()
                        return 
                    self .story_phase ="show"
            elif self .story_phase =="show":
                if self .story_characters_shown <len (self .story_text_full ):
                    self .story_typing_accum +=self ._dt *30.0 
                    while self .story_typing_accum >=1.0 and self .story_characters_shown <len (self .story_text_full ):
                        self .story_typing_accum -=1.0 
                        self .story_characters_shown +=1 
                elif self .story_object_img is not None and self .story_object_alpha >0 and self .story_object_alpha <255 :
                    self .story_object_alpha =min (255.0 ,self .story_object_alpha +3.0 *60.0 *self ._dt )
            elif self .story_phase =="exit":
                self .story_fade_alpha =min (255.0 ,self .story_fade_alpha +self .story_fade_speed *60.0 *self ._dt )
                if self .story_fade_alpha >=255 :
                    if self .story_is_level :
                        self .game_bg =self .story_next_bg 
                        self .story_from_bg =None 
                        self ._prune_backgrounds ()
                        self .story_phase ="enter"
                        self .story_fade_alpha =255 
                        self .story_fade_speed =8 
                    else :
                        if self .initial_level >0 :
                            skip_to =story_level_index_for_initial_level (self .story_entries ,self .initial_level )
                            if skip_to >self .story_idx :
                                self .story_idx =skip_to 
                            else :
                                self .story_idx +=1 
                        else :
                            self .story_idx +=1 
                        self .show_story ()
            return 
        if self .state not in ("game",):
            return 

        if self .scene_phase is not None :
            now =pygame .time .get_ticks ()
            if self .scene_phase =="enter":
                dur =1200 
                max_offset =max ([npc ["offset"]for npc in self .scene_npcs ],default =0 )
                for npc in self .scene_npcs :
                    e =now -self .scene_start -npc ["offset"]
                    if e <=0 :
                        continue 
                    p =min (e /dur ,1.0 )
                    ease =1 -(1 -p )**3 
                    npc ["x"]=npc ["start_x"]+(npc ["end_x"]-npc ["start_x"])*ease 
                if now -self .scene_start >=max_offset +dur :
                    self .scene_phase ="dialogue"
                    self .set_scene_dialogue (0 )
            elif self .scene_phase =="dialogue":
                pass 
            elif self .scene_phase =="exit":
                dur =1200 
                done =True 
                for npc in self .scene_npcs :
                    if not npc ["has_out"]:
                        continue 
                    e =now -self .scene_exit_start 
                    p =min (e /dur ,1.0 )
                    ease =1 -(1 -p )**3 
                    npc ["x"]=npc ["end_x"]+(npc ["exit_x"]-npc ["end_x"])*ease 
                    if p <1.0 :
                        done =False 
                if done :
                    self .finish_scene ()
            return 

        if self .character_entry :
            elapsed =pygame .time .get_ticks ()-self .character_entry_start 
            duration =1200 
            progress =min (elapsed /duration ,1.0 )
            end_x =self .player_stand_x 
            start_x =-150 if self .player_in_dir =="sx"else CANVAS_WIDTH +40 
            self .character_entry_x =start_x +(end_x -start_x )*progress 
            if progress >=1.0 :
                self .character_entry =False 
                if self .level_is_scene :
                    if self .level_scene_before :
                        self .start_scene (self .level_scene_before ,"scena_end")
                    else :
                        self .end_scena ()
                elif self .mode in ("auto","challenge")and self .level_scene_before :
                    self .start_scene (self .level_scene_before ,"question")
                else :
                    self .new_question ()
            return 

        if self .boss_active and self .boss_phase =="shake":
            elapsed =pygame .time .get_ticks ()-self .boss_shake_start 
            duration =2000 
            self .player_shake =True 
            if elapsed >=duration :
                self .boss_phase ="entrance"
                self .boss_entrance_start =pygame .time .get_ticks ()
            return 

        if self .boss_active and self .boss_phase =="entrance":
            elapsed =pygame .time .get_ticks ()-self .boss_entrance_start 
            duration =2000 
            progress =min (elapsed /duration ,1.0 )
            ease =1 -(1 -progress )**3 
            self .boss_x =self .boss_start_x +(self .boss_end_x -self .boss_start_x )*ease 
            if progress >=1.0 :
                self .boss_phase ="fight"
                self .player_shake =False 
                self .boss_progress =0.0 
                self .boss_questions_asked =0 
                self .boss_hit =False 
                self .boss_paused_ms =0 
                self .boss_pause_start =0 
                self .question_start =pygame .time .get_ticks ()
                self .new_question ()
            return 

        if self .boss_active and self .boss_phase =="fight":
            if self .boss_hit :
                hit_elapsed =pygame .time .get_ticks ()-self .boss_hit_start 
                if hit_elapsed >1450 :
                    self .boss_hit =False 
            if self .question_active :
                elapsed =(pygame .time .get_ticks ()-self .question_start -self .boss_paused_ms )/1000.0 
                self .boss_progress =min (elapsed /self .boss_timeout ,1.0 )
                boss_w =self .boss_hit_img .get_width ()
                fight_end =float (self .player_stand_x -boss_w +150 )if self .boss_end_x <self .player_stand_x else float (self .player_stand_x +self .char_w -150 )
                self .boss_x =self .boss_end_x +(fight_end -self .boss_end_x )*self .boss_progress 
                if not self .boss_hit :
                    self .boss_anim_frame =(pygame .time .get_ticks ()//self .boss_anim_speed )%len (self .boss_frames )
                if self .boss_progress >=1.0 :
                    self .handle_timeout ()
            else :
                if not self .wait_for_enter :
                    if self .feedback is not None and pygame .time .get_ticks ()-self .feedback_timer >1500 :
                        if self .game_over :
                            if self .mode =="challenge":
                                self .end_challenge ()
                                return 
                            self .save_session ()
                            self .state =GAME_STATE_GAME_OVER
                        else :
                            self .new_question ()
            return 

        if self .boss_active and self .boss_phase =="defeated":
            elapsed =pygame .time .get_ticks ()-self .boss_defeated_start 
            if elapsed <1500 :
                self .boss_defeated_timer =elapsed 
            else :
                fade_elapsed =elapsed -1500 
                alpha =max (0 ,255 -int (fade_elapsed /1500 *255 ))
                if alpha <=0 :
                    self .boss_active =False 
                    self .boss_phase =None 
                    if self .level_scene_after :
                        self .start_scene (self .level_scene_after ,GAME_STATE_LEVEL_COMPLETE)
                        return 
                    self .save_session ()
                    self .state =GAME_STATE_LEVEL_COMPLETE
            return 

        if self .question_active :
            elapsed =(pygame .time .get_ticks ()-self .question_start )/1000.0 
            self .monster_progress =min (elapsed /self .timeout_limit ,1.0 )
            self .monster_x =self .monster_start_x +(self .monster_end_x -self .monster_start_x )*self .monster_progress 
            if self .monster_type =="fly":
                self .monster_y_offset =45 *math .sin (self .monster_progress *6 *math .pi )
            else :
                self .monster_y_offset =0 

            if self .monster_progress >=1.0 :
                self .handle_timeout ()
        else :
            if self .wait_for_enter :
                return 
            if self .feedback is not None and pygame .time .get_ticks ()-self .feedback_timer >1500 :
                if self .game_over :
                    if self .mode =="challenge":
                        self .end_challenge ()
                        return 
                    self .save_session ()
                    self .state =GAME_STATE_GAME_OVER
                else :
                    self .new_question ()

    def draw (self ):
        if self .state ==GAME_STATE_SPLASH:
            self .draw_splash ()
        elif self .state ==GAME_STATE_PROFILE_SELECT:
            self .screen .blit (self .bg_menu ,(0 ,0 ))
            self .draw_profile ()
        elif self .state ==GAME_STATE_GAME:
            self .draw_game ()
        elif self .state ==GAME_STATE_PLAYER_EXIT:
            self .draw_player_exit ()
        elif self .state ==GAME_STATE_CELEBRATION:
            self .draw_celebration ()
        elif self .state ==GAME_STATE_LEVEL_COMPLETE:
            self .draw_level_complete ()
        elif self .state ==GAME_STATE_STORY:
            self .draw_story ()
        elif self .state ==GAME_STATE_LOADING:
            self .draw_loading ()
        elif self .state ==GAME_STATE_LEADERBOARD:
            self .draw_leaderboard ()
        else :
            if self .state in (GAME_STATE_OPTIONS,GAME_STATE_OPTIONS_AUTO,GAME_STATE_CONFIG_FIXED,GAME_STATE_CONFIG_PLUS,GAME_STATE_CONFIRM_DELETE,GAME_STATE_PROGRESS,GAME_STATE_SESSION_LOG,GAME_STATE_CHALLENGE_CONFIG):
                self .screen .blit (self .bg_options ,(0 ,0 ))
            elif self .state in (GAME_STATE_CHALLENGE_RESULT,):
                self .screen .blit (self .game_bg if getattr (self ,'game_bg',None )else self .bg_menu ,(0 ,0 ))
            else :
                self .screen .blit (self .bg_menu ,(0 ,0 ))
            if self .state ==GAME_STATE_MENU:
                self .draw_menu ()
            elif self .state ==GAME_STATE_OPTIONS:
                self .draw_options ()
            elif self .state ==GAME_STATE_CONFIRM_DELETE:
                self .draw_confirm_delete ()
            elif self .state ==GAME_STATE_TUTORIAL_PROMPT:
                self .draw_tutorial_prompt ()
            elif self .state ==GAME_STATE_OPTIONS_AUTO:
                self .draw_auto_options ()
            elif self .state ==GAME_STATE_CONFIG_FIXED:
                self .draw_config ()
            elif self .state ==GAME_STATE_CONFIG_PLUS:
                self .draw_config_plus ()
            elif self .state ==GAME_STATE_CHALLENGE_CONFIG:
                self .draw_challenge_config ()
            elif self .state ==GAME_STATE_CHALLENGE_RESULT:
                self .draw_challenge_result ()
            elif self .state ==GAME_STATE_PROGRESS:
                self .draw_progress ()
            elif self .state ==GAME_STATE_SESSION_LOG:
                self .draw_session_log ()
            elif self .state in (GAME_STATE_GAME,GAME_STATE_GAME_OVER):
                self .draw_gameover ()

        size =(self ._fit_w ,self ._fit_h )
        scaled =self ._ensure_scaled_surface (size )
        try :
            pygame .transform .scale (self .screen ,size ,scaled )
        except ValueError :
            scaled =pygame .transform .scale (self .screen ,size )
        self ._display .fill ((0 ,0 ,0 ))
        self ._display .blit (scaled ,(self ._fit_x ,self ._fit_y ))
        pygame .display .flip ()

    def _ensure_scaled_surface (self ,size ):
        # la destinazione deve avere lo stesso formato pixel del canvas: su macOS
        # il canvas e' a 24 bit mentre il display e' a 32 bit, e convert() crea
        # una superficie incompatibile con pygame.transform.scale(..., dest)
        src =self .screen
        if (self ._scaled is not None and self ._scaled .get_size ()==size
                and self ._scaled .get_masks ()==src .get_masks ()):
            return self ._scaled
        try :
            dst =pygame .Surface (size ,0 ,src .get_bitsize (),src .get_masks ())
        except (pygame .error ,ValueError ):
            dst =pygame .Surface (size ).convert ()
        self ._scaled =dst
        return dst

    def _render_cached (self ,font ,text ,color ):
        key =(id (font ),text ,color )
        surf =self ._text_cache .get (key )
        if surf is None :
            if len (self ._text_cache )>2000 :
                self ._text_cache .clear ()
            surf =font .render (text ,True ,color )
            self ._text_cache [key ]=surf 
        return surf 

    def _blit_faded (self ,surf ,pos ,alpha ):
        faded =surf .copy ()
        faded .set_alpha (max (0 ,min (255 ,int (alpha ))))
        self .screen .blit (faded ,pos )

    def _get_glow (self ,radius ,base_col ):
        key =(radius ,base_col )
        layers =self ._glow_cache .get (key )
        if layers is None :
            layers =[]
            for r in range (radius ,0 ,-3 ):
                alpha =max (0 ,200 -int (200 *(radius -r )/radius ))
                ratio =(radius -r )/radius 
                col =tuple (max (0 ,int (c *(1 -ratio *0.3 )))for c in base_col )
                surf =pygame .Surface ((r *2 ,r *2 ),pygame .SRCALPHA )
                pygame .draw .circle (surf ,(*col ,alpha ),(r ,r ),r )
                layers .append ((surf ,r ))
            self ._glow_cache [key ]=layers 
        return layers 

    def _tooltip_begin (self ):
        self .tooltip_items =[]
        if self .tooltip_state !=self .state :
            self .tooltip_state =self .state
            self .tooltip_key =None
            self .tooltip_since =0

    def _tooltip_add (self ,key ,title ,rect ):
        if key in OPTION_TOOLTIPS :
            self .tooltip_items .append ((key ,title ,rect ))

    def _tooltip_wrap (self ,text ,font ,max_width ):
        lines =[]
        current =""
        for word in text .split ():
            candidate =word if not current else current +" " +word
            if not current or font .size (candidate )[0] <=max_width :
                current =candidate
            else :
                lines .append (current )
                current =word
        if current :
            lines .append (current )
        return lines

    def _tooltip_panel_base (self ,w ,h ):
        panel =pygame .Surface ((w ,h ),pygame .SRCALPHA )
        panel .fill ((0 ,0 ,0 ,0 ))
        pygame .draw .rect (panel ,(28 ,28 ,38 ,242 ),panel .get_rect (),border_radius =10 )
        pygame .draw .rect (panel ,GOLD ,panel .get_rect (),2 ,border_radius =10 )
        return panel 

    def _tooltip_panel (self ,key ,title ):
        panel =self ._tooltip_panels .get (key )
        if panel is not None :
            return panel
        text =OPTION_TOOLTIPS .get (key ,"" )
        if not text :
            return None
        font =self .font_tiny
        lines =self ._tooltip_wrap (text ,font ,TOOLTIP_MAX_WIDTH -2 *TOOLTIP_PAD_X )
        line_h =font .get_height ()+6
        title_surf =self ._render_cached (font ,title ,GOLD ) if title else None
        widths =[font .size (line )[0] for line in lines ]
        if title_surf is not None :
            widths .append (title_surf .get_width () )
        w =max (widths )+2 *TOOLTIP_PAD_X
        h =2 *TOOLTIP_PAD_Y +len (lines )*line_h
        if title_surf is not None :
            h +=title_surf .get_height ()+8
        panel =self ._tooltip_panel_base (w ,h )
        y =TOOLTIP_PAD_Y
        if title_surf is not None :
            panel .blit (title_surf ,(TOOLTIP_PAD_X ,y ))
            y +=title_surf .get_height ()+8
        for line in lines :
            surf =self ._render_cached (font ,line ,WHITE )
            panel .blit (surf ,(TOOLTIP_PAD_X ,y ))
            y +=line_h
        self ._tooltip_panels [key ]=panel
        return panel

    def _tooltip_draw (self ,key ,title ,anchor ):
        panel =self ._tooltip_panel (key ,title )
        if panel is None :
            return
        w ,h =panel .get_size ()
        x =anchor .right +26
        if x +w >CANVAS_WIDTH -24 :
            x =anchor .left -26 -w
        x =max (24 ,min (x ,CANVAS_WIDTH -w -24 ))
        y =anchor .centery -h //2
        y =max (24 ,min (y ,CANVAS_HEIGHT -h -24 ))
        self .screen .blit (panel ,(x ,y ))

    def _tooltip_end (self ,mx ,my ):
        hit =None
        for key ,title ,rect in self .tooltip_items :
            if rect .inflate (TOOLTIP_HOVER_PAD_X ,TOOLTIP_HOVER_PAD_Y ) .collidepoint (mx ,my ):
                hit =(key ,title ,rect )
                break
        key =hit [0]if hit else None
        if key !=self .tooltip_key :
            self .tooltip_key =key
            self .tooltip_since =pygame .time .get_ticks ()
            return
        if hit is None :
            return
        if pygame .time .get_ticks () -self .tooltip_since <TOOLTIP_DELAY_MS :
            return
        self ._tooltip_draw (hit [0] ,hit [1] ,hit [2] )

    def draw_text_shadow (self ,font ,text ,color ,pos =None ,center =None ,midleft =None ,midright =None ,offset =2 ):
        ombra =self ._render_cached (font ,text ,(30 ,30 ,30 ))
        surf =self ._render_cached (font ,text ,color )
        if center is not None :
            rect =surf .get_rect (center =center )
        elif midleft is not None :
            rect =surf .get_rect (midleft =midleft )
        elif midright is not None :
            rect =surf .get_rect (midright =midright )
        else :
            rect =surf .get_rect (topleft =pos )if pos else surf .get_rect ()
        self .screen .blit (ombra ,(rect .x +offset ,rect .y +offset ))
        self .screen .blit (surf ,rect )
        return rect 

    def draw_splash (self ):
        if self .logo is None :
            return 
        elapsed =pygame .time .get_ticks ()-self .splash_start 
        logo_rect =self .logo .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT //2 ))
        self .screen .blit (self .logo ,logo_rect )

        if self .splash_skip :
            alpha =min (255 ,int (elapsed /500 *255 ))
        elif elapsed <2000 :
            alpha =255 -int (255 *elapsed /2000 )
        elif elapsed >4000 :
            alpha =int (255 *(elapsed -4000 )/1000 )
        else :
            alpha =0 
        overlay =self ._overlay
        overlay .set_alpha (alpha )
        overlay .fill (BLACK )
        self .screen .blit (overlay ,(0 ,0 ))

    def draw_profile (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        if self .profile_input_mode :
            if self .profile_gender_mode :
                title =self ._render_cached (self .font_large ,"NUOVO PROFILO",GOLD )
                rect =title .get_rect (center =(CANVAS_WIDTH //2 ,150 ))
                self .screen .blit (title ,rect )

                nome_label =self ._render_cached (self .font_small ,f"Profilo: {self .profile_input }",WHITE )
                rect =nome_label .get_rect (center =(CANVAS_WIDTH //2 ,300 ))
                self .screen .blit (nome_label ,rect )

                prompt =self ._render_cached (self .font_medium ,"Seleziona il personaggio:",WHITE )
                rect =prompt .get_rect (center =(CANVAS_WIDTH //2 ,450 ))
                self .screen .blit (prompt ,rect )

                for i ,key in enumerate (("F","M")):
                    sx =CANVAS_WIDTH //2 -465 +i *510 
                    y =555 
                    prof_img =self .char_data [key ]["profile"]
                    img_w ,img_h =prof_img .get_size ()
                    box_h =max (135 ,img_h +30 )
                    box_rect =pygame .Rect (sx ,y ,420 ,box_h )
                    hovered =box_rect .collidepoint (mx ,my )
                    bg_col =(80 ,80 ,100 )if hovered else (60 ,60 ,70 )
                    pygame .draw .rect (self .screen ,bg_col ,box_rect ,border_radius =12 )
                    if hovered :
                        pygame .draw .rect (self .screen ,GOLD ,box_rect ,2 ,border_radius =12 )
                    if prof_img :
                        cx =sx +(420 -img_w )//2 
                        cy =y +(box_h -img_h )//2 
                        self .screen .blit (prof_img ,(cx ,cy ))

            else :
                title =self ._render_cached (self .font_large ,"NUOVO PROFILO",GOLD )
                rect =title .get_rect (center =(CANVAS_WIDTH //2 ,180 ))
                self .screen .blit (title ,rect )

                lbl =self ._render_cached (self .font_small ,"Inserisci il nome:",WHITE )
                rect =lbl .get_rect (center =(CANVAS_WIDTH //2 ,390 ))
                self .screen .blit (lbl ,rect )

                txt_only =self ._render_cached (self .font_input ,self .profile_input ,WHITE )
                tw =txt_only .get_width ()
                cursor_visible =pygame .time .get_ticks ()%1000 <500
                cur_surf =self ._render_cached (self .font_input ,"|",WHITE )
                cw =cur_surf .get_width ()
                total_w =tw +cw
                box_center_x =CANVAS_WIDTH //2
                txt_x =box_center_x -total_w //2
                input_rect =pygame .Rect (txt_x ,495 -txt_only .get_height ()//2 ,total_w ,txt_only .get_height ())
                box_rect =input_rect .inflate (60 ,24 )
                box_rect .width =max (box_rect .width ,300 )
                box_rect .centerx =box_center_x
                pygame .draw .rect (self .screen ,(40 ,40 ,60 ),box_rect ,border_radius =12 )
                pygame .draw .rect (self .screen ,(100 ,100 ,180 ),box_rect ,2 ,border_radius =12 )
                ombra =self ._render_cached (self .font_input ,self .profile_input ,(30 ,30 ,30 ))
                self .screen .blit (ombra ,(txt_x +2 ,495 -txt_only .get_height ()//2 +2 ))
                self .screen .blit (txt_only ,(txt_x ,495 -txt_only .get_height ()//2 ))
                if cursor_visible :
                    self .screen .blit (cur_surf ,(txt_x +tw ,495 -cur_surf .get_height ()//2 ))

                if self .profile_input :
                    hint =self ._render_cached (self .font_small ,"",GRAY )
                    rect =hint .get_rect (center =(CANVAS_WIDTH //2 ,570 ))
                    self .screen .blit (hint ,rect )
                back =self ._render_cached (self .font_small ,"",GRAY )
                rect =back .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -90 ))
                self .screen .blit (back ,rect )
            return 

        title =self ._render_cached (self .font_large ,"SELEZIONA PROFILO",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        voci =self .profiles +["Nuovo profilo"]
        nuovo_idx =len (self .profiles )
        for i ,voce in enumerate (voci ):
            y =255 +i *90 
            txt =self ._render_cached (self .font_medium ,voce ,WHITE )
            rect =txt .get_rect (midleft =(CANVAS_WIDTH //2 -300 ,y ))
            thumb =self ._profile_thumb (self ._profile_gender (voce ))if i <nuovo_idx else None 
            thumb_rect =thumb .get_rect (midright =(CANVAS_WIDTH //2 -330 ,y ))if thumb else None 
            hit =rect .union (thumb_rect )if thumb_rect else rect 
            hovered =hit .collidepoint (mx ,my )
            if hovered :
                self .profile_cursor =i 
                txt =self ._render_cached (self .font_medium ,voce ,GOLD )
            if thumb_rect is not None :
                self .screen .blit (thumb ,thumb_rect )
            self .screen .blit (txt ,rect )
            if i <nuovo_idx and voce ==self .current_profile :
                ok =self ._render_cached (self .font_small ,"(attivo)",GRAY )
                rect =ok .get_rect (midleft =(CANVAS_WIDTH //2 +450 ,y ))
                self .screen .blit (ok ,rect )

    def blit_link_icon (self ,img ,rect ):
        w ,h =img .get_size ()
        self .screen .blit (img ,(rect .x +(rect .w -w )//2 ,rect .y +(rect .h -h )//2 ))

    def _profile_gender (self ,nome ):
        cache =getattr (self ,"_profile_gender_cache",None )
        if cache is None :
            cache =self ._profile_gender_cache ={}
        if nome in cache :
            return cache [nome ]
        gender ="F"
        path =os .path .join (PROFILES_DIR ,sanitize_profile_name (nome ),"config.json")
        if os .path .exists (path ):
            data =load_json_file (path )
            if isinstance (data ,dict ):
                g =data .get ("gender",data .get ("genere"))
                if g in ("F","M"):
                    gender =g 
        cache [nome ]=gender 
        return gender 

    def _profile_thumb (self ,gender ,size =66 ):
        gender =gender if gender in ("F","M")else "F"
        cache =getattr (self ,"_menu_profile_thumbs",None )
        if cache is None :
            cache =self ._menu_profile_thumbs ={}
        key =(gender ,size )
        if key not in cache :
            data =self .char_data .get (gender ,self .char_data ["F"])
            src =data .get ("profile")or data ["idle"][0 ]
            cache [key ]=pygame .transform .smoothscale (src ,(size ,size ))
        return cache [key ]

    def _draw_menu_tooltip (self ,anchor ,label ):
        txt =self ._render_cached (self .font_tiny ,label ,WHITE )
        w =txt .get_width ()+2 *TOOLTIP_PAD_X
        h =txt .get_height ()+2 *TOOLTIP_PAD_Y
        panel =self ._tooltip_panel_base (w ,h )
        panel .blit (txt ,(TOOLTIP_PAD_X ,TOOLTIP_PAD_Y ))
        x =max (24 ,min (anchor .left ,CANVAS_WIDTH -w -24 ))
        y =anchor .bottom +10
        if y +h >CANVAS_HEIGHT -24 :
            y =anchor .top -h -10
        self .screen .blit (panel ,(x ,y ))

    def _draw_menu_profile_tooltip (self ,anchor ):
        self ._draw_menu_tooltip (anchor ,self .current_profile or "Profilo" )

    def draw_menu (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (180 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_title ,"MATH WIZARD",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,150 ))
        self .screen .blit (title ,rect )

        subtitle =self ._render_cached (self .font_small ,"Impara divertendoti!",WHITE )
        rect =subtitle .get_rect (center =(CANVAS_WIDTH //2 ,240 ))
        self .screen .blit (subtitle ,rect )

        opzioni =[
        ("Storia","Affronta un'avventura nel regno di Math, con incremento automatico della difficoltà."),
        ("Allenamento","Scegli le varie impostazioni per una sfida breve a difficoltà costante"),
        ("Sfida","Sfida online: 50 o 100 domande a difficoltà crescente in 10 secondi."),
        ]
        self .menu_btn_rects =[ ]
        for i ,(tit ,desc )in enumerate (opzioni ):
            y =420 +i *150 
            bloccata =tit =="Sfida"and not self .challenge_available ()
            opt =self ._render_cached (self .font_medium ,tit ,GRAY if bloccata else WHITE )
            rect =opt .get_rect (midleft =(CANVAS_WIDTH //2 -450 ,y ))
            hit =rect .inflate (30 ,15 )
            self .menu_btn_rects .append (hit )
            if hit .collidepoint (mx ,my )and not bloccata :
                self .menu_cursor =i 
                opt =self ._render_cached (self .font_medium ,tit ,GOLD )
            self .screen .blit (opt ,rect )
            desc_surf =self ._render_cached (self .font_tiny ,desc ,GRAY )
            rect =desc_surf .get_rect (midleft =(CANVAS_WIDTH //2 -450 ,y +50 ))
            self .screen .blit (desc_surf ,rect )
            if bloccata :
                lock =self ._render_cached (self .font_tiny ,"Completa tutte le storie per sbloccare",GOLD )
                rect =lock .get_rect (midleft =(CANVAS_WIDTH //2 +180 ,y ))
                self .screen .blit (lock ,rect )

            # gear icon
        cx ,cy =CANVAS_WIDTH -67 ,67 
        gear_scaled =self .gear_img 
        rect =gear_scaled .get_rect (center =(cx ,cy ))
        gear_hover =rect .collidepoint (mx ,my )
        if gear_hover :
            pygame .draw .rect (self .screen ,GOLD ,rect .inflate (12 ,12 ),2 ,border_radius =9 )
        self .screen .blit (gear_scaled ,rect )
        if gear_hover :
            self ._draw_menu_tooltip (rect ,"Impostazioni")

        # miniatura del maghetto/streghetta del profilo attivo, a fianco dell'ingranaggio
        thumb =self ._profile_thumb (getattr (self ,"config_gender","F"),gear_scaled .get_width ())
        thumb_rect =thumb .get_rect (center =(cx -gear_scaled .get_width ()-30 ,cy ))
        hover_prof =thumb_rect .collidepoint (mx ,my )
        if hover_prof :
            pygame .draw .rect (self .screen ,GOLD ,thumb_rect .inflate (12 ,12 ),2 ,border_radius =9 )
        self .screen .blit (thumb ,thumb_rect )
        self .menu_profile_rect =thumb_rect .inflate (20 ,16 )
        if hover_prof :
            # stesso ancoraggio dell'ingranaggio per allineare i tooltip in altezza e a destra
            self ._draw_menu_profile_tooltip (rect )

        self .update_link_rect =None 
        if self .update_available :
            upd_txt =self ._render_cached (self .font_small ,"E' disponibile una nuova versione di Math Wizard!",GOLD )
            upd_rect =upd_txt .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -85 ))
            self .update_link_rect =upd_rect .inflate (30 ,15 )
            if self .update_link_rect .collidepoint (mx ,my ):
                upd_txt =self ._render_cached (self .font_small ,"E' disponibile una nuova versione di Math Wizard!",WHITE )
            self .screen .blit (upd_txt ,upd_rect )

        exit_txt =self ._render_cached (self .font_small ,"ESCI",WHITE )
        exit_rect =exit_txt .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -24 ))
        self .menu_exit_rect =exit_rect .inflate (30 ,15 )
        if self .menu_exit_rect .collidepoint (mx ,my ):
            exit_txt =self ._render_cached (self .font_small ,"ESCI",GOLD )
        self .screen .blit (exit_txt ,exit_rect )

        version_surf =self ._render_cached (self .font_tiny ,f"v{self .version }",GRAY )
        rect =version_surf .get_rect (bottomright =(CANVAS_WIDTH -12 ,CANVAS_HEIGHT -12 ))
        self .screen .blit (version_surf ,rect )

        icon_size =45 
        icon_x =24 
        coffee_txt =self ._render_cached (self .font_small ,"Offrimi un caffè",WHITE )
        coffee_rect =coffee_txt .get_rect (bottomleft =(icon_x +icon_size +15 ,CANVAS_HEIGHT -24 ))
        if coffee_rect .collidepoint (mx ,my ):
            coffee_txt =self ._render_cached (self .font_small ,"Offrimi un caffè",GOLD )
            coffee_rect =coffee_txt .get_rect (bottomleft =(icon_x +icon_size +15 ,CANVAS_HEIGHT -24 ))
        coffee_icon_rect =pygame .Rect (icon_x ,coffee_rect .centery -icon_size //2 ,icon_size ,icon_size )
        self .blit_link_icon (self .kofi_icon ,coffee_icon_rect )
        self .screen .blit (coffee_txt ,coffee_rect )
        self .coffee_menu_rect =coffee_rect .union (coffee_icon_rect )

    def _options_layout (self ):
        plus =bool (self .plus_unlocked )
        schermo ="Schermo: " +("intero"if self .fullscreen else ("finestra " +self .window_mode ))
        if plus :
            voci =["Progressi","Classifica Online",schermo ,None ,None ,"Tutorial","Log Sessioni","Elimina profilo attuale"]
            idx ={"progress":0 ,"classifica":1 ,"schermo":2 ,"mus":3 ,"sfx":4 ,"tutorial":5 ,"session_log":6 ,"delete":7 }
        else :
            voci =["Progressi",schermo ,None ,None ,"Tutorial","Log Sessioni","Elimina profilo attuale"]
            idx ={"progress":0 ,"classifica":-1 ,"schermo":1 ,"mus":2 ,"sfx":3 ,"tutorial":4 ,"session_log":5 ,"delete":6 }
        voci_y =[200 ,280 ,360 ,440 ,520 ,600 ,680 ,760 ][:len (voci )]
        return voci ,voci_y ,idx

    def draw_options (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"OPZIONI",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        voci ,voci_y ,opt_idx =self ._options_layout ()
        self .options_btn_rects =[ ]
        for i ,voce in enumerate (voci ):
            if voce is None :
                continue
            y =voci_y [i ]
            color =RED if i ==opt_idx ["delete"]else WHITE
            txt =self ._render_cached (self .font_medium ,voce ,color )
            rect =txt .get_rect (center =(CANVAS_WIDTH //2 ,y +31 ))
            hit =rect .inflate (30 ,15 )
            self .options_btn_rects .append ((i ,hit ))
            if hit .collidepoint (mx ,my ):
                self .options_cursor =i
                txt =self ._render_cached (self .font_medium ,voce ,GOLD )
            self .screen .blit (txt ,rect )

        mus_y =voci_y [opt_idx ["mus"]]
        mus_lbl =self ._render_cached (self .font_medium ,"Musica:",WHITE )
        mus_rect =mus_lbl .get_rect (midright =(CANVAS_WIDTH //2 -15 ,mus_y +25 ))
        self .screen .blit (mus_lbl ,mus_rect )
        lw ,vw ,rw =45 ,60 ,45
        sx_m =CANVAS_WIDTH //2 -15 +15
        self .opt_mus_minus =pygame .Rect (sx_m ,mus_y +2 ,lw ,46 )
        self .opt_mus_plus =pygame .Rect (sx_m +lw +vw ,mus_y +2 ,rw ,46 )
        hover_mm =self .opt_mus_minus .collidepoint (mx ,my )
        hover_mp =self .opt_mus_plus .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_mm else (70 ,70 ,80 ),self .opt_mus_minus ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(sx_m +lw ,mus_y +2 ,vw ,46 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_mp else (70 ,70 ,80 ),self .opt_mus_plus ,border_radius =6 )
        if hover_mm :
            pygame .draw .rect (self .screen ,GOLD ,self .opt_mus_minus ,2 ,border_radius =6 )
        if hover_mp :
            pygame .draw .rect (self .screen ,GOLD ,self .opt_mus_plus ,2 ,border_radius =6 )
        self .screen .blit (self ._render_cached (self .font_tiny ,"-",WHITE ),self ._render_cached (self .font_tiny ,"-",WHITE ).get_rect (center =self .opt_mus_minus .center ))
        self .screen .blit (self ._render_cached (self .font_tiny ,"+",WHITE ),self ._render_cached (self .font_tiny ,"+",WHITE ).get_rect (center =self .opt_mus_plus .center ))
        mus_val =self ._render_cached (self .font_tiny ,str (self .music_volume ),WHITE )
        self .screen .blit (mus_val ,mus_val .get_rect (center =(sx_m +lw +vw //2 ,mus_y +25 )))

        sfx_y =voci_y [opt_idx ["sfx"]]
        sfx_lbl =self ._render_cached (self .font_medium ,"Effetti sonori:",WHITE )
        sfx_lbl_w =sfx_lbl .get_width ()
        sfx_block_w =sfx_lbl_w +15 +lw +vw +rw 
        sfx_block_x =CANVAS_WIDTH //2 -sfx_block_w //2
        sfx_lbl_rect =sfx_lbl .get_rect (midleft =(sfx_block_x ,sfx_y +25 ))
        self .screen .blit (sfx_lbl ,sfx_lbl_rect )
        sx_s =sfx_block_x +sfx_lbl_w +15
        self .opt_sfx_minus =pygame .Rect (sx_s ,sfx_y +2 ,lw ,46 )
        self .opt_sfx_plus =pygame .Rect (sx_s +lw +vw ,sfx_y +2 ,rw ,46 )
        hover_sm =self .opt_sfx_minus .collidepoint (mx ,my )
        hover_sp =self .opt_sfx_plus .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_sm else (70 ,70 ,80 ),self .opt_sfx_minus ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(sx_s +lw ,sfx_y +2 ,vw ,46 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_sp else (70 ,70 ,80 ),self .opt_sfx_plus ,border_radius =6 )
        if hover_sm :
            pygame .draw .rect (self .screen ,GOLD ,self .opt_sfx_minus ,2 ,border_radius =6 )
        if hover_sp :
            pygame .draw .rect (self .screen ,GOLD ,self .opt_sfx_plus ,2 ,border_radius =6 )
        self .screen .blit (self ._render_cached (self .font_tiny ,"-",WHITE ),self ._render_cached (self .font_tiny ,"-",WHITE ).get_rect (center =self .opt_sfx_minus .center ))
        self .screen .blit (self ._render_cached (self .font_tiny ,"+",WHITE ),self ._render_cached (self .font_tiny ,"+",WHITE ).get_rect (center =self .opt_sfx_plus .center ))
        sfx_val =self ._render_cached (self .font_tiny ,str (self .sfx_volume ),WHITE )
        self .screen .blit (sfx_val ,sfx_val .get_rect (center =(sx_s +lw +vw //2 ,sfx_y +25 )))

        credits =[
        f"v{self .version }",
        "Concept, development, and organization: TheFactor82",
        "Development, Beta testing: SL, GA, WF",
        "Graphics: Elena",
        ]
        y =CANVAS_HEIGHT -88 -len (credits )*33 

        for line in credits :
            surf =self ._render_cached (self .font_tiny ,line ,GRAY )
            rect =surf .get_rect (bottomright =(CANVAS_WIDTH -30 ,y ))
            self .screen .blit (surf ,rect )
            y +=33 

        icon_size =45 
        coffee_txt =self ._render_cached (self .font_small ,"Offrimi un caffè",WHITE )
        coffee_rect =coffee_txt .get_rect (bottomright =(CANVAS_WIDTH -30 ,CANVAS_HEIGHT -72 ))
        if coffee_rect .collidepoint (mx ,my ):
            coffee_txt =self ._render_cached (self .font_small ,"Offrimi un caffè",GOLD )
            coffee_rect =coffee_txt .get_rect (bottomright =(CANVAS_WIDTH -30 ,CANVAS_HEIGHT -72 ))
        coffee_icon_rect =pygame .Rect (coffee_rect .left -12 -icon_size ,coffee_rect .centery -icon_size //2 ,icon_size ,icon_size )
        self .blit_link_icon (self .kofi_icon ,coffee_icon_rect )
        self .screen .blit (coffee_txt ,coffee_rect )
        self .coffee_options_rect =coffee_rect .union (coffee_icon_rect )

        link_txt =self ._render_cached (self .font_small ,"Progetto Github",WHITE )
        link_rect =link_txt .get_rect (bottomright =(CANVAS_WIDTH -30 ,CANVAS_HEIGHT -15 ))
        if link_rect .collidepoint (mx ,my ):
            link_txt =self ._render_cached (self .font_small ,"Progetto Github",GOLD )
            link_rect =link_txt .get_rect (bottomright =(CANVAS_WIDTH -30 ,CANVAS_HEIGHT -15 ))
        link_icon_rect =pygame .Rect (link_rect .left -12 -icon_size ,link_rect .centery -icon_size //2 ,icon_size ,icon_size )
        self .blit_link_icon (self .git_icon ,link_icon_rect )
        self .screen .blit (link_txt ,link_rect )
        self .repo_link_rect =link_rect .union (link_icon_rect )

        back_txt =self ._render_cached (self .font_small ,"Indietro",WHITE )
        back_rect =back_txt .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -30 ))
        self .options_back_rect =back_rect .inflate (30 ,15 )
        if self .options_back_rect .collidepoint (mx ,my ):
            back_txt =self ._render_cached (self .font_small ,"Indietro",GOLD )
        self .screen .blit (back_txt ,back_rect )

    def draw_progress (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"PROGRESSI",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        ops =[
            ("moltiplicazione","Moltiplicazione"),
            ("addizione","Addizione"),
            ("sottrazione","Sottrazione"),
            ("divisione","Divisione"),
        ]
        bar_x =430
        bar_w =420
        bar_h =22
        row_gap =140
        for i ,(key ,label )in enumerate (ops ):
            y =240 +i *row_gap
            lv =self .num_story_levels if self .story_completed .get (key ,False )else max (0 ,self .story_progress .get (key ,0 ))
            total =self .num_story_levels 
            pct =int (100 *lv /max (1 ,total ))
            lbl =self ._render_cached (self .font_small ,label ,WHITE )
            lbl_rect =lbl .get_rect (midright =(bar_x -15 ,y +bar_h //2 ))
            self .screen .blit (lbl ,lbl_rect )
            pygame .draw .rect (self .screen ,(60 ,60 ,70 ),(bar_x ,y ,bar_w ,bar_h ),border_radius =6 )
            fill_w =int (bar_w *min (lv ,total )/max (1 ,total ))
            if fill_w >0 :
                pygame .draw .rect (self .screen ,SEL_BLUE ,(bar_x ,y ,fill_w ,bar_h ),border_radius =6 )
            pct_txt =self ._render_cached (self .font_small ,f"{pct }%",WHITE )
            pct_rect =pct_txt .get_rect (midleft =(bar_x +bar_w +15 ,y +bar_h //2 ))
            self .screen .blit (pct_txt ,pct_rect )
            if self .story_completed .get (key ,False ):
                element =STORY_ELEMENTS .get (key ,"water")
                if not hasattr (self ,"_pendant_imgs"):
                    self ._pendant_imgs ={}
                if self ._pendant_imgs .get (element )is None :
                    img =safe_load_image (resource_path (os .path .join ("graphics","misc","pendant_%s.png"%element )))
                    self ._pendant_imgs [element ]=scale_to_fit (img ,(100 ,100 ))
                pin =self ._pendant_imgs [element ]
                self .screen .blit (pin ,pin .get_rect (midleft =(bar_x +bar_w +140 ,y +bar_h //2 )))

        back_txt =self ._render_cached (self .font_small ,"Indietro",WHITE )
        back_rect =back_txt .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -30 ))
        self .progress_back_rect =back_rect .inflate (30 ,15 )
        if self .progress_back_rect .collidepoint (mx ,my ):
            back_txt =self ._render_cached (self .font_small ,"Indietro",GOLD )
        self .screen .blit (back_txt ,back_rect )

    draw_progressi =draw_progress

    def draw_confirm_delete (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"ELIMINA PROFILO",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,200 ))
        self .screen .blit (title ,rect )

        msg =self ._render_cached (self .font_medium ,f"Vuoi eliminare il profilo \"{self .current_profile }\"?",WHITE )
        rect =msg .get_rect (center =(CANVAS_WIDTH //2 ,400 ))
        self .screen .blit (msg ,rect )

        warn =self ._render_cached (self .font_small ,"Sessioni, progressi e configurazioni verranno cancellati definitivamente.",RED )
        rect =warn .get_rect (center =(CANVAS_WIDTH //2 ,500 ))
        self .screen .blit (warn ,rect )

        yes_txt =self ._render_cached (self .font_medium ,"Sì",WHITE )
        yes_rect =yes_txt .get_rect (center =(CANVAS_WIDTH //2 -250 ,650 ))
        self .confirm_yes_rect =yes_rect .inflate (40 ,20 )
        if self .confirm_yes_rect .collidepoint (mx ,my ):
            yes_txt =self ._render_cached (self .font_medium ,"Sì",GOLD )
        self .screen .blit (yes_txt ,yes_rect )

        no_txt =self ._render_cached (self .font_medium ,"No",WHITE )
        no_rect =no_txt .get_rect (center =(CANVAS_WIDTH //2 +250 ,650 ))
        self .confirm_no_rect =no_rect .inflate (40 ,20 )
        if self .confirm_no_rect .collidepoint (mx ,my ):
            no_txt =self ._render_cached (self .font_medium ,"No",GOLD )
        self .screen .blit (no_txt ,no_rect )

    def draw_auto_options (self ):
        mx ,my =self ._mouse_pos ()
        self ._tooltip_begin ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"OPZIONI - STORIA",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        sx =540
        lw ,vw ,rw =45 ,60 ,45

        # Operazione
        y =260
        label_o =self ._render_cached (self .font_tiny ,"Operazione",WHITE )
        rect =label_o .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_o ,rect )
        self ._tooltip_add ("operazione","Operazione",rect )
        ops_list =[("moltiplicazione","Moltiplicazione"),("addizione","Addizione"),("sottrazione","Sottrazione"),("divisione","Divisione")]
        bx =540
        self .opzioni_auto_op_buttons =[]
        for op_key ,op_label in ops_list :
            bw =280
            bh =62
            btn_rect =pygame .Rect (bx ,y ,bw ,bh )
            selected =self .config_story_operation ==op_key
            hovered =btn_rect .collidepoint (mx ,my )
            if selected :
                bg_col =(60 ,130 ,200 )
            elif hovered :
                bg_col =(90 ,90 ,100 )
            else :
                bg_col =(70 ,70 ,80 )
            if selected or hovered :
                pygame .draw .rect (self .screen ,GOLD if hovered else (100 ,180 ,255 ),btn_rect ,2 if hovered else 1 ,border_radius =6 )
            pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =6 )
            surf =self ._render_cached (self .font_small ,op_label ,WHITE )
            self .screen .blit (surf ,surf .get_rect (center =btn_rect .center ))
            self .opzioni_auto_op_buttons .append (btn_rect )
            bx +=bw +18
        if self .options_cursor ==0:
            ops_keys =["moltiplicazione","addizione","sottrazione","divisione"]
            sel_idx =ops_keys .index (self .config_story_operation )
            focus_rect =self .opzioni_auto_op_buttons [sel_idx ].inflate (12 ,12 )
            pygame .draw .rect (self .screen ,(255 ,255 ,100 ),focus_rect ,3 ,border_radius =9 )

        # Difficoltà (barra scorrevole)
        y =370
        label_d =self ._render_cached (self .font_tiny ,"Difficoltà",WHITE )
        rect =label_d .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_d ,rect )
        self ._tooltip_add ("difficolta","Difficoltà",rect )
        focused =self .options_cursor ==1
        bar_x =540
        bar_w =400
        bar_h =12
        bar_y =y +19
        arrow_l =36
        arrow_r =36
        dl_rect =pygame .Rect (bar_x ,y +2 ,arrow_l ,46 )
        dr_rect =pygame .Rect (bar_x +arrow_l +bar_w ,y +2 ,arrow_r ,46 )
        self .diff_bar_rect =pygame .Rect (bar_x +arrow_l ,bar_y ,bar_w ,bar_h )
        self .diff_left_rect =dl_rect
        self .diff_right_rect =dr_rect
        if focused :
            pygame .draw .rect (self .screen ,SEL_BLUE ,(bar_x -5 ,y -3 ,arrow_l +bar_w +arrow_r +10 ,57 ),0 ,border_radius =6 )
        hover_dl =dl_rect .collidepoint (mx ,my )
        hover_dr =dr_rect .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_dl else (70 ,70 ,80 ),dl_rect ,border_radius =6 )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_dr else (70 ,70 ,80 ),dr_rect ,border_radius =6 )
        if hover_dl :
            pygame .draw .rect (self .screen ,GOLD ,dl_rect ,2 ,border_radius =6 )
        if hover_dr :
            pygame .draw .rect (self .screen ,GOLD ,dr_rect ,2 ,border_radius =6 )
        arr_l =self ._render_cached (self .font_tiny ,"<",WHITE )
        arr_r =self ._render_cached (self .font_tiny ,">",WHITE )
        self .screen .blit (arr_l ,arr_l .get_rect (center =dl_rect .center ))
        self .screen .blit (arr_r ,arr_r .get_rect (center =dr_rect .center ))
        pygame .draw .rect (self .screen ,(50 ,50 ,60 ),(bar_x +arrow_l ,bar_y ,bar_w ,bar_h ),border_radius =6 )
        min_dp =self .min_difficulty_position ()
        max_dp =max (min_dp +1 ,self .max_difficulty_position ())
        dp_range =max (1 ,max_dp -min_dp )
        ratio =(self .difficulty_position -min_dp )/dp_range 
        ind_w =max (16 ,bar_w //max (8 ,dp_range +2 ))
        ind_x =bar_x +arrow_l +int (ratio *(bar_w -ind_w ))
        ind_rect =pygame .Rect (ind_x ,bar_y -6 ,ind_w ,bar_h +12 )
        self .diff_indicator_rect =ind_rect
        pygame .draw .rect (self .screen ,(120 ,160 ,220 ),ind_rect ,border_radius =6 )
        pygame .draw .rect (self .screen ,(180 ,210 ,255 ),ind_rect ,1 ,border_radius =6 )
        dp =self .difficulty_position
        if dp <=5 :
            diff_label ="1a elementare"
        elif dp <=13 :
            diff_label ="2a elementare"
        elif dp <=22 :
            diff_label ="3a elementare"
        elif dp <=30 :
            diff_label ="4a elementare"
        else :
            diff_label ="5a elementare"
        range_surf =self ._render_cached (self .font_tiny ,diff_label ,GRAY )
        self .screen .blit (range_surf ,range_surf .get_rect (midleft =(bar_x +arrow_l +bar_w +arrow_r +15 ,y +25 )))

        # Livello iniziale
        y =480
        label_l =self ._render_cached (self .font_tiny ,"Livello iniziale",WHITE )
        rect =label_l .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_l ,rect )
        self ._tooltip_add ("livello_iniziale","Livello iniziale",rect )
        focused =self .options_cursor ==2
        minus_rect2 =pygame .Rect (sx ,y ,lw ,51 )
        plus_rect2 =pygame .Rect (sx +lw +vw ,y ,rw ,51 )
        hover_minus2 =minus_rect2 .collidepoint (mx ,my )
        hover_plus2 =plus_rect2 .collidepoint (mx ,my )
        if focused :
            pygame .draw .rect (self .screen ,SEL_BLUE ,(sx -3 ,y -3 ,lw +vw +rw +6 ,57 ),0 ,border_radius =6 )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus2 else (70 ,70 ,80 ),minus_rect2 ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(sx +lw ,y ,vw ,51 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus2 else (70 ,70 ,80 ),plus_rect2 ,border_radius =6 )
        if hover_minus2 :
            pygame .draw .rect (self .screen ,GOLD ,minus_rect2 ,2 ,border_radius =6 )
        if hover_plus2 :
            pygame .draw .rect (self .screen ,GOLD ,plus_rect2 ,2 ,border_radius =6 )
        minus =self ._render_cached (self .font_tiny ,"-",WHITE )
        plus =self ._render_cached (self .font_tiny ,"+",WHITE )
        self .screen .blit (minus ,minus .get_rect (center =(sx +lw //2 ,y +25 )))
        self .screen .blit (plus ,plus .get_rect (center =(sx +lw +vw +rw //2 ,y +25 )))
        l_surf =self ._render_cached (self .font_tiny ,str (self .initial_level +1 ),WHITE )
        self .screen .blit (l_surf ,l_surf .get_rect (center =(sx +lw +vw //2 ,y +25 )))
        mx_il =self .max_initial_level ()
        prog_surf =self ._render_cached (self .font_tiny ,f"(max {max (1 ,mx_il +1 )})",GRAY )
        self .screen .blit (prog_surf ,prog_surf .get_rect (midleft =(sx +lw +vw +rw +15 ,y +25 )))
        act_lv =self .difficulty_position +self .initial_level +1
        act_surf =self ._render_cached (self .font_tiny ,f"→ lv.{act_lv }",GRAY )
        self .screen .blit (act_surf ,act_surf .get_rect (midleft =(sx +lw +vw +rw +120 ,y +25 )))

        # Timeout
        y =590
        label_t =self ._render_cached (self .font_tiny ,"Timeout (secondi)",WHITE )
        rect =label_t .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_t ,rect )
        self ._tooltip_add ("timeout","Timeout (secondi)",rect )
        focused =self .options_cursor ==3
        minus_rect =pygame .Rect (sx ,y ,lw ,51 )
        plus_rect =pygame .Rect (sx +lw +vw ,y ,rw ,51 )
        hover_minus =minus_rect .collidepoint (mx ,my )
        hover_plus =plus_rect .collidepoint (mx ,my )
        if focused :
            pygame .draw .rect (self .screen ,SEL_BLUE ,(sx -3 ,y -3 ,lw +vw +rw +6 ,57 ),0 ,border_radius =6 )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus else (70 ,70 ,80 ),minus_rect ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(sx +lw ,y ,vw ,51 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus else (70 ,70 ,80 ),plus_rect ,border_radius =6 )
        if hover_minus :
            pygame .draw .rect (self .screen ,GOLD ,minus_rect ,2 ,border_radius =12 )
        if hover_plus :
            pygame .draw .rect (self .screen ,GOLD ,plus_rect ,2 ,border_radius =12 )
        minus =self ._render_cached (self .font_tiny ,"-",WHITE )
        plus =self ._render_cached (self .font_tiny ,"+",WHITE )
        self .screen .blit (minus ,minus .get_rect (center =(sx +lw //2 ,y +25 )))
        self .screen .blit (plus ,plus .get_rect (center =(sx +lw +vw +rw //2 ,y +25 )))
        t_surf =self ._render_cached (self .font_tiny ,str (self .auto_timeout ),WHITE )
        self .screen .blit (t_surf ,t_surf .get_rect (center =(sx +lw +vw //2 ,y +25 )))

        # Riduzione timeout
        y =690
        label_rt =self ._render_cached (self .font_tiny ,"Riduzione timeout",WHITE )
        rect =label_rt .get_rect (midleft =(120 ,y +27 ))
        self .screen .blit (label_rt ,rect )
        self ._tooltip_add ("riduzione_timeout","Riduzione timeout",rect )
        toggle_rect =pygame .Rect (540 ,y ,279 ,54 )
        self .story_timeout_reduction_rect =toggle_rect
        self ._tooltip_add ("riduzione_timeout","Riduzione timeout",toggle_rect )
        on =bool (getattr (self ,"story_timeout_reduction",True ))
        hover_tog =toggle_rect .collidepoint (mx ,my )
        bg_tog =(SEL_BLUE if hover_tog else (100 ,150 ,220 ))if on else ((80 ,80 ,90 )if hover_tog else (60 ,60 ,70 ))
        pygame .draw .rect (self .screen ,bg_tog ,toggle_rect ,border_radius =9 )
        if hover_tog :
            pygame .draw .rect (self .screen ,GOLD ,toggle_rect ,2 ,border_radius =9 )
        val_txt ="ON"if on else "OFF"
        val_surf =self ._render_cached (self .font_tiny ,val_txt ,WHITE )
        self .screen .blit (val_surf ,val_surf .get_rect (center =(679 ,y +27 )))

            # CONFERMA
        y_conf =800
        conf_rect =pygame .Rect (CANVAS_WIDTH //2 -165 ,y_conf ,330 ,69 )
        self .auto_confirm_rect =conf_rect
        hover_conf =conf_rect .collidepoint (mx ,my )
        bg_conf =(50 ,140 ,50 )if hover_conf else (40 ,120 ,40 )
        if hover_conf :
            pygame .draw .rect (self .screen ,GOLD ,(CANVAS_WIDTH //2 -168 ,y_conf -3 ,336 ,75 ),3 ,border_radius =12 )
        pygame .draw .rect (self .screen ,bg_conf ,conf_rect ,border_radius =12 )
        conf_txt =self ._render_cached (self .font_tiny ,"CONFERMA",WHITE )
        rect_c =conf_txt .get_rect (center =(CANVAS_WIDTH //2 ,y_conf +34 ))
        self .screen .blit (conf_txt ,rect_c )
        self ._tooltip_end (mx ,my )

    def draw_config (self ):
        mx ,my =self ._mouse_pos ()
        self ._tooltip_begin ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"OPZIONI - ALLENAMENTO",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        ops =["moltiplicazione","addizione","sottrazione","divisione"]
        op_idx =ops .index (self .config_operation )
        addition =self .config_operation =="addizione"
        subtraction =self .config_operation =="sottrazione"
        division =self .config_operation =="divisione"

        def row_y (r ):
            base =[225 ,315 ,435 ,555 ,630 ,705 ,780 ,855 ,900 ]
            cell_h ,gap =45 ,10
            pool_items =20
            subrows_pool =(pool_items +9 )//10
            pool_extra =max (0 ,(subrows_pool -2 ))*(cell_h +gap )
            offset =0 
            if r >=2 :
                offset +=pool_extra 
            if r >=3 :
                offset +=pool_extra 
            return base [r ]+offset 

            # Row 0: Operazione
        row =0 
        y =row_y (row )
        label_op =self ._render_cached (self .font_tiny ,"Operazione",WHITE )
        rect =label_op .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_op ,rect )
        self ._tooltip_add ("operazione","Operazione",rect )
        opzioni_op =["Moltiplicazione","Addizione","Sottrazione","Divisione"]
        grid_w =10 *115 +9 *10
        btn_w =290
        btn_step =(grid_w -btn_w )//3
        for i ,nome in enumerate (opzioni_op ):
            sx =540 +i *btn_step
            sel =i ==op_idx 
            btn_rect =pygame .Rect (sx ,y ,btn_w ,62 )
            hovered =btn_rect .collidepoint (mx ,my )
            bg_col =(100 ,150 ,220 )if sel and hovered else SEL_BLUE if sel else (80 ,80 ,90 )if hovered else (60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =6 )
            if hovered :
                pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 ,border_radius =6 )
            txt =self ._render_cached (self .font_small ,nome ,WHITE )
            rect_t =txt .get_rect (center =(sx +btn_w //2 ,y +31 ))
            self .screen .blit (txt ,rect_t )

            # Row 1-2: Pool A / Pool B (8-col grid)
        labels =["Operando A","Operando B"]
        pools =[self .config ["pool_a"],self .config ["pool_b"]]
        cols_u =10
        multiplication =self .config_operation =="moltiplicazione"
        for ri in range (2 ):
            row =1 +ri 
            y_base =row_y (row )
            label =self ._render_cached (self .font_tiny ,labels [ri ],WHITE )
            rect =label .get_rect (midleft =(120 ,y_base +25 ))
            self .screen .blit (label ,rect )
            self ._tooltip_add ("pool_a"if ri ==0 else "pool_b",labels [ri ],rect )

            items =20
            subrows =(items +cols_u -1 )//cols_u 
            cell_w ,cell_h =115 ,45 
            gap =10 
            grid_x =540 
            for sr in range (subrows ):
                sy =y_base +sr *(cell_h +gap )
                for c in range (cols_u ):
                    idx =sr *cols_u +c 
                    if idx >=items :
                        break 
                    sx =grid_x +c *(cell_w +gap )
                    if multiplication :
                        selected =pools [ri ][idx ]
                        txt =str (idx )
                    else :
                        start =idx *10
                        end =min (start +9 ,199 )
                        selected =any (pools [ri ][start :start +10 ])
                        txt =f"{start }-{end }"
                    cell_rect =pygame .Rect (sx ,sy ,cell_w ,cell_h )
                    hovered_cell =cell_rect .collidepoint (mx ,my )
                    bg_col =(100 ,150 ,220 )if selected and hovered_cell else SEL_BLUE if selected else (80 ,80 ,90 )if hovered_cell else (60 ,60 ,70 )
                    pygame .draw .rect (self .screen ,bg_col ,cell_rect ,border_radius =6 )
                    if hovered_cell :
                        pygame .draw .rect (self .screen ,GOLD ,cell_rect ,2 ,border_radius =6 )
                    t =self ._render_cached (self .font_tiny ,txt ,WHITE )
                    rt =t .get_rect (center =(sx +cell_w //2 ,sy +cell_h //2 ))
                    self .screen .blit (t ,rt )

                    # Row 3: Risultato Minimo + Risultato Massimo
        row =3 
        y =row_y (row )
        lw ,vw ,rw =45 ,60 ,45
        label_rm =self ._render_cached (self .font_tiny ,"Risultato Minimo",WHITE )
        rect =label_rm .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_rm ,rect )
        self ._tooltip_add ("risultato_minimo","Risultato Minimo",rect )
        sx_min =540
        minus_rect_min =pygame .Rect (sx_min ,y ,lw ,51 )
        plus_rect_min =pygame .Rect (sx_min +lw +vw ,y ,rw ,51 )
        hover_minus_min =minus_rect_min .collidepoint (mx ,my )
        hover_plus_min =plus_rect_min .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus_min else (70 ,70 ,80 ),minus_rect_min ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(sx_min +lw ,y ,vw ,51 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus_min else (70 ,70 ,80 ),plus_rect_min ,border_radius =6 )
        if hover_minus_min :
            pygame .draw .rect (self .screen ,GOLD ,minus_rect_min ,2 ,border_radius =6 )
        if hover_plus_min :
            pygame .draw .rect (self .screen ,GOLD ,plus_rect_min ,2 ,border_radius =6 )
        minus =self ._render_cached (self .font_tiny ,"-",WHITE )
        plus =self ._render_cached (self .font_tiny ,"+",WHITE )
        self .screen .blit (minus ,minus .get_rect (center =(sx_min +lw //2 ,y +25 )))
        self .screen .blit (plus ,plus .get_rect (center =(sx_min +lw +vw +rw //2 ,y +25 )))
        rm_surf =self ._render_cached (self .font_tiny ,str (self .config ["risultato_minimo"]),WHITE )
        self .screen .blit (rm_surf ,rm_surf .get_rect (center =(sx_min +lw +vw //2 ,y +25 )))

        label_rma =self ._render_cached (self .font_tiny ,"Risultato Massimo",WHITE )
        rect =label_rma .get_rect (midleft =(1020 ,y +25 ))
        self .screen .blit (label_rma ,rect )
        self ._tooltip_add ("risultato_massimo","Risultato Massimo",rect )
        sx_max =1400
        minus_rect_max =pygame .Rect (sx_max ,y ,lw ,51 )
        plus_rect_max =pygame .Rect (sx_max +lw +vw ,y ,rw ,51 )
        hover_minus_max =minus_rect_max .collidepoint (mx ,my )
        hover_plus_max =plus_rect_max .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus_max else (70 ,70 ,80 ),minus_rect_max ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(sx_max +lw ,y ,vw ,51 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus_max else (70 ,70 ,80 ),plus_rect_max ,border_radius =6 )
        if hover_minus_max :
            pygame .draw .rect (self .screen ,GOLD ,minus_rect_max ,2 ,border_radius =6 )
        if hover_plus_max :
            pygame .draw .rect (self .screen ,GOLD ,plus_rect_max ,2 ,border_radius =6 )
        self .screen .blit (minus ,minus .get_rect (center =(sx_max +lw //2 ,y +25 )))
        self .screen .blit (plus ,plus .get_rect (center =(sx_max +lw +vw +rw //2 ,y +25 )))
        rma_surf =self ._render_cached (self .font_tiny ,str (self .config ["risultato_massimo"]),WHITE )
        self .screen .blit (rma_surf ,rma_surf .get_rect (center =(sx_max +lw +vw //2 ,y +25 )))

                    # Row 4: Prestito / Risultato intero / Riporto
        row =4 
        y =row_y (row )
        if subtraction :
            label_p =self ._render_cached (self .font_tiny ,"Prestito (%)",WHITE )
            rect =label_p .get_rect (midleft =(120 ,y +25 ))
            self .screen .blit (label_p ,rect )
            self ._tooltip_add ("prestito","Prestito (%)",rect )
            lw ,vw ,rw =45 ,60 ,45
            px =540
            minus_rect_p =pygame .Rect (px ,y ,lw ,51 )
            plus_rect_p =pygame .Rect (px +lw +vw ,y ,rw ,51 )
            hover_minus_p =minus_rect_p .collidepoint (mx ,my )
            hover_plus_p =plus_rect_p .collidepoint (mx ,my )
            pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus_p else (70 ,70 ,80 ),minus_rect_p ,border_radius =6 )
            pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(px +lw ,y ,vw ,51 ))
            pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus_p else (70 ,70 ,80 ),plus_rect_p ,border_radius =6 )
            if hover_minus_p :
                pygame .draw .rect (self .screen ,GOLD ,minus_rect_p ,2 ,border_radius =6 )
            if hover_plus_p :
                pygame .draw .rect (self .screen ,GOLD ,plus_rect_p ,2 ,border_radius =6 )
            minus =self ._render_cached (self .font_tiny ,"-",WHITE )
            plus =self ._render_cached (self .font_tiny ,"+",WHITE )
            self .screen .blit (minus ,minus .get_rect (center =(px +lw //2 ,y +25 )))
            self .screen .blit (plus ,plus .get_rect (center =(px +lw +vw +rw //2 ,y +25 )))
            pre_surf =self ._render_cached (self .font_tiny ,str (self .config ["prestito"]),WHITE )
            self .screen .blit (pre_surf ,pre_surf .get_rect (center =(px +lw +vw //2 ,y +25 )))
        elif division :
            locked_bg =(85 ,85 ,95 )
            label_r =self ._render_cached (self .font_tiny ,"Risultato intero",WHITE )
            rect =label_r .get_rect (midleft =(120 ,y +25 ))
            self .screen .blit (label_r ,rect )
            self ._tooltip_add ("risultato_intero","Risultato intero",rect )
            toggle_rect =pygame .Rect (540 ,y ,279 ,54 )
            pygame .draw .rect (self .screen ,locked_bg ,toggle_rect ,border_radius =9 )
            ri_txt ="ON (sempre)"
            ri_val =self ._render_cached (self .font_tiny ,ri_txt ,WHITE )
            rect_rv =ri_val .get_rect (center =(679 ,y +27 ))
            self .screen .blit (ri_val ,rect_rv )
        elif addition :
            label_rp =self ._render_cached (self .font_tiny ,"Riporto (%)",WHITE )
            rect =label_rp .get_rect (midleft =(120 ,y +25 ))
            self .screen .blit (label_rp ,rect )
            self ._tooltip_add ("riporto","Riporto (%)",rect )
            rx =540
            minus_rect =pygame .Rect (rx ,y ,lw ,51 )
            plus_rect =pygame .Rect (rx +lw +vw ,y ,rw ,51 )
            hover_minus =minus_rect .collidepoint (mx ,my )
            hover_plus =plus_rect .collidepoint (mx ,my )
            pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus else (70 ,70 ,80 ),minus_rect ,border_radius =6 )
            pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(rx +lw ,y ,vw ,51 ))
            pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus else (70 ,70 ,80 ),plus_rect ,border_radius =6 )
            if hover_minus :
                pygame .draw .rect (self .screen ,GOLD ,minus_rect ,2 ,border_radius =6 )
            if hover_plus :
                pygame .draw .rect (self .screen ,GOLD ,plus_rect ,2 ,border_radius =6 )
            self .screen .blit (minus ,minus .get_rect (center =(rx +lw //2 ,y +25 )))
            self .screen .blit (plus ,plus .get_rect (center =(rx +lw +vw +rw //2 ,y +25 )))
            rp_val =self .config .get ("riporto",0 )
            rp_surf =self ._render_cached (self .font_tiny ,str (rp_val ),WHITE )
            self .screen .blit (rp_surf ,rp_surf .get_rect (center =(rx +lw +vw //2 ,y +25 )))

            # Row 5: Domande
        row =5
        y =row_y (row )
        label_q =self ._render_cached (self .font_tiny ,"Domande",WHITE )
        rect =label_q .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_q ,rect )
        self ._tooltip_add ("domande","Domande",rect )
        qx =540 
        lw ,vw ,rw =45 ,60 ,45 
        minus_rect =pygame .Rect (qx ,y ,lw ,51 )
        plus_rect =pygame .Rect (qx +lw +vw ,y ,rw ,51 )
        hover_minus =minus_rect .collidepoint (mx ,my )
        hover_plus =plus_rect .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus else (70 ,70 ,80 ),minus_rect ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(qx +lw ,y ,vw ,51 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus else (70 ,70 ,80 ),plus_rect ,border_radius =6 )
        if hover_minus :
            pygame .draw .rect (self .screen ,GOLD ,minus_rect ,2 ,border_radius =6 )
        if hover_plus :
            pygame .draw .rect (self .screen ,GOLD ,plus_rect ,2 ,border_radius =6 )
        minus =self ._render_cached (self .font_tiny ,"-",WHITE )
        plus =self ._render_cached (self .font_tiny ,"+",WHITE )
        self .screen .blit (minus ,minus .get_rect (center =(qx +lw //2 ,y +25 )))
        self .screen .blit (plus ,plus .get_rect (center =(qx +lw +vw +rw //2 ,y +25 )))
        q_surf =self ._render_cached (self .font_tiny ,str (self .config ["domande"]),WHITE )
        self .screen .blit (q_surf ,q_surf .get_rect (center =(qx +lw +vw //2 ,y +25 )))

        # Row 6: Commutazione
        row =6
        y =row_y (row )
        swap_locked =subtraction or division
        locked_bg =(85 ,85 ,95 )
        toggle_rect =pygame .Rect (540 ,y ,279 ,54 )
        hover_toggle =toggle_rect .collidepoint (mx ,my )and not swap_locked
        if swap_locked :
            bg_swap =locked_bg 
        else :
            bg_swap =(100 ,150 ,220 )if (self .config ["swap"]and hover_toggle )else SEL_BLUE if self .config ["swap"]else (80 ,80 ,90 )if hover_toggle else (60 ,60 ,70 )
        pygame .draw .rect (self .screen ,bg_swap ,toggle_rect ,border_radius =9 )
        if hover_toggle :
            pygame .draw .rect (self .screen ,GOLD ,toggle_rect ,2 ,border_radius =9 )
        if swap_locked :
            sw_txt ="ON (sempre)"
        else :
            sw_txt ="ON"if self .config ["swap"]else "OFF"
        swap_label =self ._render_cached (self .font_tiny ,"Commuta A/B",WHITE )
        rect_sl =swap_label .get_rect (midleft =(120 ,y +27 ))
        self .screen .blit (swap_label ,rect_sl )
        self ._tooltip_add ("swap","Commuta A/B",rect_sl )
        swap_val =self ._render_cached (self .font_tiny ,sw_txt ,WHITE )
        rect_sv =swap_val .get_rect (center =(679 ,y +27 ))
        self .screen .blit (swap_val ,rect_sv )

        # Row 7: Timeout
        row =7 
        y =row_y (row )
        label_t =self ._render_cached (self .font_tiny ,"Timeout (secondi)",WHITE )
        rect =label_t .get_rect (midleft =(120 ,y +25 ))
        self .screen .blit (label_t ,rect )
        self ._tooltip_add ("timeout","Timeout (secondi)",rect )
        tx =540 
        lw ,vw ,rw =45 ,60 ,45 
        minus_rect =pygame .Rect (tx ,y ,lw ,51 )
        plus_rect =pygame .Rect (tx +lw +vw ,y ,rw ,51 )
        hover_minus =minus_rect .collidepoint (mx ,my )
        hover_plus =plus_rect .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_minus else (70 ,70 ,80 ),minus_rect ,border_radius =6 )
        pygame .draw .rect (self .screen ,(40 ,40 ,50 ),(tx +lw ,y ,vw ,51 ))
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hover_plus else (70 ,70 ,80 ),plus_rect ,border_radius =6 )
        if hover_minus :
            pygame .draw .rect (self .screen ,GOLD ,minus_rect ,2 ,border_radius =6 )
        if hover_plus :
            pygame .draw .rect (self .screen ,GOLD ,plus_rect ,2 ,border_radius =6 )
        minus =self ._render_cached (self .font_tiny ,"-",WHITE )
        plus =self ._render_cached (self .font_tiny ,"+",WHITE )
        self .screen .blit (minus ,minus .get_rect (center =(tx +lw //2 ,y +25 )))
        self .screen .blit (plus ,plus .get_rect (center =(tx +lw +vw +rw //2 ,y +25 )))
        t_surf =self ._render_cached (self .font_tiny ,str (self .config ["timeout"]),WHITE )
        self .screen .blit (t_surf ,t_surf .get_rect (center =(tx +lw +vw //2 ,y +25 )))

        # Row 8: CONFERMA
        row =8 
        y =row_y (row )
        conf_rect =pygame .Rect (CANVAS_WIDTH //2 -165 ,y ,330 ,69 )
        hover_conf =conf_rect .collidepoint (mx ,my )
        bg_conf =(50 ,140 ,50 )if hover_conf else (40 ,120 ,40 )
        if hover_conf :
            pygame .draw .rect (self .screen ,GOLD ,(CANVAS_WIDTH //2 -168 ,y -3 ,336 ,75 ),3 ,border_radius =12 )
        pygame .draw .rect (self .screen ,bg_conf ,conf_rect ,border_radius =12 )
        start_txt =self ._render_cached (self .font_tiny ,"CONFERMA",WHITE )
        rect_s =start_txt .get_rect (center =(CANVAS_WIDTH //2 ,y +34 ))
        self .screen .blit (start_txt ,rect_s )
        self ._tooltip_end (mx ,my )

    def draw_config_plus (self ):
        mx ,my =self ._mouse_pos ()
        self ._tooltip_begin ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title_txt ="OPZIONI - STORIA +"if self .mode =="auto"else "OPZIONI - ALLENAMENTO +"
        title =self ._render_cached (self .font_large ,title_txt ,GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        is_fixed =self .mode !="auto"
        if is_fixed :
            show_c =self .config_plus_three_operands
            show_btns =self .config_plus_mixed_operations
            row2_y =560 if show_c else 425
            grid_y =425
            rows =[
            (200 ,"Operando Mancante",bool (self .config_plus_missing_operand ),0 ,"missing_operand" ),
            (275 ,"Disuguaglianze",bool (self .config_plus_inequalities ),1 ,"inequalities" ),
            (350 ,"Tre Operandi",bool (self .config_plus_three_operands ),2 ,"three_operands" ),
            (row2_y ,"Operazioni Miste",bool (self .config_plus_mixed_operations ),3 ,"mixed_ops" ),
            ]
        else :
            show_c =self .config_plus_three_operands
            show_btns =False
            row2_y =None
            grid_y =590
            rows =[
            (340 ,"Operando Mancante",bool (self .config_plus_missing_operand ),0 ,"missing_operand" ),
            (420 ,"Disuguaglianze",bool (self .config_plus_inequalities ),1 ,"inequalities" ),
            (500 ,"Tre Operandi",bool (self .config_plus_three_operands ),2 ,"three_operands" ),
            ]
        self .plus_toggle_rect =None
        self .plus_toggle_rect_ineq =None
        self .plus_toggle_rect3 =None
        self .plus_toggle_rect_mixed =None
        for y_tog ,label ,on ,idx ,tip_key in rows :
            toggle_rect =pygame .Rect (540 ,y_tog ,279 ,54 )
            if idx ==0 :
                self .plus_toggle_rect =toggle_rect
            elif idx ==1 :
                self .plus_toggle_rect_ineq =toggle_rect
            elif idx ==2 :
                self .plus_toggle_rect3 =toggle_rect
            else :
                self .plus_toggle_rect_mixed =toggle_rect
            disabled =(idx ==0 and self .config_plus_inequalities )or (idx ==1 and self .config_plus_missing_operand )
            hover_tog =toggle_rect .collidepoint (mx ,my )and not disabled
            focus =getattr (self ,'config_plus_cursor',0 )==idx and not disabled
            if disabled :
                bg_tog =(170 ,170 ,180 )
            elif on :
                bg_tog =(100 ,150 ,220 )if hover_tog else SEL_BLUE
            else :
                bg_tog =(80 ,80 ,90 )if hover_tog else (60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg_tog ,toggle_rect ,border_radius =9 )
            if hover_tog or focus :
                pygame .draw .rect (self .screen ,GOLD ,toggle_rect ,2 ,border_radius =9 )
            txt_col =GRAY if disabled else WHITE
            lbl_tog =self ._render_cached (self .font_tiny ,label ,txt_col )
            rect_l =lbl_tog .get_rect (midleft =(120 ,y_tog +27 ))
            self .screen .blit (lbl_tog ,rect_l )
            self ._tooltip_add (tip_key ,label ,rect_l )
            val_txt ="ON"if on else "OFF"
            val_surf =self ._render_cached (self .font_tiny ,val_txt ,txt_col )
            rect_v =val_surf .get_rect (center =(679 ,y_tog +27 ))
            self .screen .blit (val_surf ,rect_v )

        if show_c :
            pool_c =self .config .get ("pool_c")
            if pool_c is not None :
                y_pool_c =grid_y 
                label_c =self ._render_cached (self .font_tiny ,"Operando C",WHITE )
                rect =label_c .get_rect (midleft =(120 ,y_pool_c +25 ))
                self .screen .blit (label_c ,rect )
                self ._tooltip_add ("pool_c","Operando C",rect )
                multiplication =self .config_operation =="moltiplicazione"
                items =20
                cols_u =10
                subrows =(items +cols_u -1 )//cols_u
                cell_w ,cell_h =115 ,45
                gap =10
                grid_x =540
                for sr in range (subrows ):
                    sy =y_pool_c +sr *(cell_h +gap )
                    for c in range (cols_u ):
                        idx =sr *cols_u +c
                        if idx >=items :
                            break
                        sx =grid_x +c *(cell_w +gap )
                        if multiplication :
                            selected =pool_c [idx ]
                            txt =str (idx )
                        else :
                            start =idx *10
                            end =min (start +9 ,199 )
                            selected =any (pool_c [start :start +10 ])
                            txt =f"{start }-{end }"
                        cell_rect =pygame .Rect (sx ,sy ,cell_w ,cell_h )
                        hovered_cell =cell_rect .collidepoint (mx ,my )
                        bg_col =(100 ,150 ,220 )if selected and hovered_cell else SEL_BLUE if selected else (80 ,80 ,90 )if hovered_cell else (60 ,60 ,70 )
                        pygame .draw .rect (self .screen ,bg_col ,cell_rect ,border_radius =6 )
                        if hovered_cell :
                            pygame .draw .rect (self .screen ,GOLD ,cell_rect ,2 ,border_radius =6 )
                        t =self ._render_cached (self .font_tiny ,txt ,WHITE )
                        rt =t .get_rect (center =(sx +cell_w //2 ,sy +cell_h //2 ))
                        self .screen .blit (t ,rt )

        if show_btns :
            opzioni_op =["Moltiplicazione","Addizione","Sottrazione","Divisione"]
            ops =["moltiplicazione","addizione","sottrazione","divisione"]
            self .plus_mixed_op_rects ={}
            btn_w =295
            btn_step =btn_w +20
            y_btn =row2_y +75
            for i ,nome in enumerate (opzioni_op ):
                sx =540 +i *btn_step
                btn_rect =pygame .Rect (sx ,y_btn ,btn_w ,62 )
                self .plus_mixed_op_rects [ops [i ]]=btn_rect
                on_btn =bool (self .config_plus_mixed_ops .get (ops [i ]))or ops [i ]==self .config_operation
                hovered_btn =btn_rect .collidepoint (mx ,my )
                bg_col =(100 ,150 ,220 )if on_btn and hovered_btn else SEL_BLUE if on_btn else (80 ,80 ,90 )if hovered_btn else (60 ,60 ,70 )
                pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =6 )
                if ops [i ]==self .config_operation or hovered_btn :
                    pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 ,border_radius =6 )
                txt =self ._render_cached (self .font_small ,nome ,WHITE )
                rect_t =txt .get_rect (center =(sx +btn_w //2 ,y_btn +31 ))
                self .screen .blit (txt ,rect_t )
        else :
            self .plus_mixed_op_rects ={}

        if getattr (self ,'config_plus_cursor',0 )==(4 if is_fixed else 3 ):
            pygame .draw .rect (self .screen ,(255 ,255 ,100 ),(CANVAS_WIDTH //2 -168 ,714 ,336 ,75 ),3 ,border_radius =12 )
        y_conf =717
        conf_rect =pygame .Rect (CANVAS_WIDTH //2 -165 ,y_conf ,330 ,69 )
        hover_conf =conf_rect .collidepoint (mx ,my )
        bg_conf =(50 ,140 ,50 )if hover_conf else (40 ,120 ,40 )
        if hover_conf :
            pygame .draw .rect (self .screen ,GOLD ,(CANVAS_WIDTH //2 -168 ,y_conf -3 ,336 ,75 ),3 ,border_radius =12 )
        pygame .draw .rect (self .screen ,bg_conf ,conf_rect ,border_radius =12 )
        conf_txt =self ._render_cached (self .font_tiny ,"CONFERMA",WHITE )
        rect_c =conf_txt .get_rect (center =(CANVAS_WIDTH //2 ,y_conf +34 ))
        self .screen .blit (conf_txt ,rect_c )
        self ._tooltip_end (mx ,my )

    def draw_challenge_config (self ):
        mx ,my =self ._mouse_pos ()
        self ._tooltip_begin ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"SFIDA",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        self .screen .blit (title ,rect )

        sub =self ._render_cached (self .font_small ,"Scegli operazione e numero di domande",WHITE )
        rect =sub .get_rect (center =(CANVAS_WIDTH //2 ,205 ))
        self .screen .blit (sub ,rect )

        note =self ._render_cached (self .font_tiny ,f"Timeout: {CHALLENGE_TIMEOUT } secondi (fisso) - difficoltà crescente fino a completare le domande",GRAY )
        rect =note .get_rect (center =(CANVAS_WIDTH //2 ,262 ))
        self .screen .blit (note ,rect )

        op_nomi =["Moltiplicazione","Addizione","Sottrazione","Divisione"]
        ops =["moltiplicazione","addizione","sottrazione","divisione"]
        y_op =340
        lbl =self ._render_cached (self .font_tiny ,"Operazione",WHITE )
        rect =lbl .get_rect (midleft =(120 ,y_op +31 ))
        self .screen .blit (lbl ,rect )
        self ._tooltip_add ("operazione","Operazione",rect )
        self .challenge_op_buttons =[]
        btn_w =295
        for i ,nome in enumerate (op_nomi ):
            sx =540 +i *(btn_w +20 )
            btn_rect =pygame .Rect (sx ,y_op ,btn_w ,62 )
            self .challenge_op_buttons .append (btn_rect )
            selected =ops [i ]==self .challenge_operation
            hovered =btn_rect .collidepoint (mx ,my )
            bg_col =SEL_BLUE if selected else (80 ,80 ,90 )if hovered else (60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =6 )
            if selected or hovered or self .challenge_cursor ==0 :
                pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 if (selected or hovered)else 1 ,border_radius =6 )
            txt =self ._render_cached (self .font_small ,nome ,WHITE )
            self .screen .blit (txt ,txt .get_rect (center =(sx +btn_w //2 ,y_op +31 )))

        y_tot =470
        lbl =self ._render_cached (self .font_tiny ,"Domande",WHITE )
        rect =lbl .get_rect (midleft =(120 ,y_tot +31 ))
        self .screen .blit (lbl ,rect )
        self ._tooltip_add ("sfida_domande","Domande",rect )
        self .challenge_total_buttons =[]
        for i ,value in enumerate (CHALLENGE_TOTAL_OPTIONS ):
            sx =540 +i *(btn_w +20 )
            btn_rect =pygame .Rect (sx ,y_tot ,btn_w ,62 )
            self .challenge_total_buttons .append (btn_rect )
            selected =value ==self .challenge_total
            hovered =btn_rect .collidepoint (mx ,my )
            bg_col =SEL_BLUE if selected else (80 ,80 ,90 )if hovered else (60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =6 )
            if selected or hovered or self .challenge_cursor ==1 :
                pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 if (selected or hovered)else 1 ,border_radius =6 )
            txt =self ._render_cached (self .font_small ,str (value ),WHITE )
            self .screen .blit (txt ,txt .get_rect (center =(sx +btn_w //2 ,y_tot +31 )))

        y_conf =620
        if self .challenge_cursor ==2 :
            pygame .draw .rect (self .screen ,(255 ,255 ,100 ),(CANVAS_WIDTH //2 -168 ,y_conf -3 ,336 ,75 ),3 ,border_radius =12 )
        conf_rect =pygame .Rect (CANVAS_WIDTH //2 -165 ,y_conf ,330 ,69 )
        hover_conf =conf_rect .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(50 ,140 ,50 )if hover_conf else (40 ,120 ,40 ),conf_rect ,border_radius =12 )
        if hover_conf :
            pygame .draw .rect (self .screen ,GOLD ,(CANVAS_WIDTH //2 -168 ,y_conf -3 ,336 ,75 ),3 ,border_radius =12 )
        conf_txt =self ._render_cached (self .font_tiny ,"CONFERMA",WHITE )
        self .screen .blit (conf_txt ,conf_txt .get_rect (center =(CANVAS_WIDTH //2 ,y_conf +34 )))
        self .challenge_confirm_rect =conf_rect 
        self ._tooltip_end (mx ,my )

    def draw_leaderboard (self ):
        mx ,my =self ._mouse_pos ()
        self .screen .blit (self .leaderboard_bg ,(0 ,0 ))
        overlay =self ._overlay
        overlay .set_alpha (150 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"CLASSIFICA ONLINE",GOLD )
        self .screen .blit (title ,title .get_rect (center =(CANVAS_WIDTH //2 ,74 )))
        op_name =CHALLENGE_OPERATION_SYMBOLS .get (self .leaderboard_operation )
        sub_text =f"Sfide da {self .leaderboard_total } domande"
        if op_name :
            sub_text +=f" - solo {op_name }"
        sub =self ._render_cached (self .font_tiny ,sub_text ,WHITE )
        self .screen .blit (sub ,sub .get_rect (center =(CANVAS_WIDTH //2 ,132 )))

        self .leaderboard_50_rect =None
        self .leaderboard_100_rect =None
        self .leaderboard_back_rect =None
        self .leaderboard_op_rects =[]

        btn_y =CANVAS_HEIGHT -134
        btn_h =58
        op_w =68
        op_gap =10
        op_sep =28
        cnt_w =200
        cnt_gap =20
        back_w =180
        ops =list (LEADERBOARD_FILTER_ORDER )
        ops_w =len (ops )*op_w +(len (ops )-1 )*op_gap
        group_w =ops_w +op_sep +2 *cnt_w +2 *cnt_gap +back_w
        gx =(CANVAS_WIDTH -group_w )//2

        for operation in ops :
            symbol =CHALLENGE_OPERATION_SYMBOLS .get (operation ,"?")
            rect =pygame .Rect (gx ,btn_y ,op_w ,btn_h )
            gx +=op_w +op_gap
            selected =self .leaderboard_operation ==operation
            hovered =rect .collidepoint (mx ,my )
            pygame .draw .rect (self .screen ,SEL_BLUE if selected else (80 ,80 ,90 )if hovered else (60 ,60 ,70 ),rect ,border_radius =9 )
            pygame .draw .rect (self .screen ,GOLD ,rect ,2 if (selected or hovered )else 1 ,border_radius =9 )
            txt =self ._render_cached (self .font_small ,symbol ,WHITE )
            self .screen .blit (txt ,txt .get_rect (center =rect .center ))
            self .leaderboard_op_rects .append ((operation ,rect ))

        gx +=op_sep -op_gap
        for i ,(label ,total )in enumerate ([("50",50 ),("100",100 )]):
            rect =pygame .Rect (gx +i *(cnt_w +cnt_gap ),btn_y ,cnt_w ,btn_h )
            hovered =rect .collidepoint (mx ,my )
            selected =self .leaderboard_total ==total
            pygame .draw .rect (self .screen ,SEL_BLUE if selected else (80 ,80 ,90 )if hovered else (60 ,60 ,70 ),rect ,border_radius =9 )
            pygame .draw .rect (self .screen ,GOLD ,rect ,2 if (selected or hovered )else 1 ,border_radius =9 )
            txt =self ._render_cached (self .font_tiny ,label ,WHITE )
            self .screen .blit (txt ,txt .get_rect (center =rect .center ))
            if total ==50 :
                self .leaderboard_50_rect =rect
            else :
                self .leaderboard_100_rect =rect
        back_rect =pygame .Rect (gx +2 *cnt_w +2 *cnt_gap ,btn_y ,back_w ,btn_h )
        hovered_b =back_rect .collidepoint (mx ,my )
        pygame .draw .rect (self .screen ,(90 ,90 ,100 )if hovered_b else (60 ,60 ,70 ),back_rect ,border_radius =9 )
        pygame .draw .rect (self .screen ,GOLD ,back_rect ,2 if hovered_b else 1 ,border_radius =9 )
        back_txt =self ._render_cached (self .font_tiny ,"INDIETRO",WHITE )
        self .screen .blit (back_txt ,back_txt .get_rect (center =back_rect .center ))
        self .leaderboard_back_rect =back_rect

        pane_x ,pane_w ,pane_top ,pane_h ,vis =self ._leaderboard_layout ()
        pane_bottom =pane_top +pane_h

        if self .leaderboard_loading :
            load_txt =self ._render_cached (self .font_small ,"Caricamento classifica...",WHITE )
            self .screen .blit (load_txt ,load_txt .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT //2 )))
            return
        if self .leaderboard_error :
            msg_text =self .leaderboard_error
            low =msg_text .lower ()
            if "getaddrinfo" in low or "connection error" in low or "errno 11001" in low or "name or service not known" in low or "temporarily unavailable" in low :
                msg_text ="Connessione al server classifica non riuscita."
            msg =self ._render_cached (self .font_small ,msg_text ,RED )
            self .screen .blit (msg ,msg .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT //2 )))
            return

        rows =self .leaderboard_rows
        headers =["Pos.","Giocatore","Operazione","C/S","T. medio","T. tot."]
        col_xs =[]
        acc =pane_x
        for ratio in LEADERBOARD_COL_RATIOS :
            col_w =int (pane_w *ratio )
            col_xs .append (acc )
            acc +=col_w

        header_y =pane_top +6
        for i ,h in enumerate (headers ):
            surf =self ._render_cached (self .font_tiny ,h ,GOLD )
            rect =surf .get_rect (midleft =(col_xs [i ]+14 ,header_y +14 ))
            self .screen .blit (surf ,rect )
        line_y =header_y +LEADERBOARD_HEADER_H -14
        pygame .draw .line (self .screen ,GOLD ,(pane_x +12 ,line_y ),(pane_x +pane_w -12 ,line_y ),2 )

        row_h =LEADERBOARD_ROW_H
        start =self .leaderboard_scroll
        my_uuid =getattr (self ,'profile_uuid',None )
        for idx in range (start ,min (start +vis ,len (rows ))):
            r =rows [idx ]
            y =line_y +4 +(idx -start )*row_h
            if y +row_h -4 >pane_bottom :
                break
            is_me =str (r .get ("uuid")or "")==str (my_uuid or "")
            row_rect =pygame .Rect (pane_x +12 ,y ,pane_w -24 ,row_h -6 )
            if is_me :
                pygame .draw .rect (self .screen ,(120 ,100 ,30 ),row_rect ,border_radius =6 )
            else :
                if idx %2 ==0 :
                    pygame .draw .rect (self .screen ,(40 ,40 ,50 ),row_rect ,border_radius =6 )
            name =str (r .get ("name")or "?")
            try :
                avg =float (r .get ("average_time")or 0 )
            except (TypeError ,ValueError ):
                avg =0
            try :
                total_time =float (r .get ("total_time")or 0 )
            except (TypeError ,ValueError ):
                total_time =0
            op =str (r .get ("operation")or "")
            symbol =CHALLENGE_OPERATION_SYMBOLS .get (op ,"?")
            c_s =f"{r .get ('correct')or 0 }/{r .get ('wrong')or 0 }"
            fields =[str (idx +1 ),name ,symbol ,c_s ,f"{avg :.1f}s",format_total_time (total_time )]
            for i ,val in enumerate (fields ):
                if i ==1 :
                    val =val [:30 ]
                surf =self ._render_cached (self .font_log ,val ,GOLD if is_me else WHITE )
                rect =surf .get_rect (midleft =(col_xs [i ]+14 ,y +row_h //2 -3 ))
                self .screen .blit (surf ,rect )
            if is_me :
                me_txt =self ._render_cached (self .font_log ,"TU",GOLD )
                self .screen .blit (me_txt ,me_txt .get_rect (midright =(pane_x +pane_w -22 ,y +row_h //2 -3 )))

        if len (rows )==0 :
            empty_txt =self ._render_cached (self .font_small ,"Nessun risultato ancora.",WHITE )
            self .screen .blit (empty_txt ,empty_txt .get_rect (center =(pane_x +pane_w //2 ,pane_top +pane_h //2 )))

        if len (rows )>vis :
            bar_h =max (30 ,pane_h *vis //len (rows ))
            bar_y =pane_top +(pane_h -bar_h )*(self .leaderboard_scroll )//max (1 ,len (rows )-vis )
            pygame .draw .rect (self .screen ,(70 ,70 ,85 ),(pane_x +pane_w -16 ,pane_top ,8 ,pane_h ),border_radius =4 )
            pygame .draw .rect (self .screen ,GOLD ,(pane_x +pane_w -16 ,bar_y ,8 ,bar_h ),border_radius =4 )


    def draw_challenge_result (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        self .challenge_yes_rect =None
        self .challenge_no_rect =None

        if self .lives <=0 :
            self .draw_text_shadow (self .font_title ,"GAME OVER",RED ,center =(CANVAS_WIDTH //2 ,80 ))
        else :
            self .draw_text_shadow (self .font_title ,"SFIDA COMPLETATA",GOLD ,center =(CANVAS_WIDTH //2 ,80 ))

        total_correct =sum (v ["corrette"]for v in self .stats .values ())
        total_wrong =sum (v ["sbagliate"]for v in self .stats .values ())
        average_time =sum (self .answer_times )/len (self .answer_times )if self .answer_times else 0 

        lines =[
        (f"Operazione: {self .challenge_operation .capitalize ()}",WHITE ),
        (f"Corrette: {total_correct }",GREEN ),
        (f"Sbagliate: {total_wrong }",RED ),
        (f"Domande: {self .questions_asked }/{self .total_questions }",WHITE ),
        (f"Tempo medio: {average_time :.1f}s",WHITE ),
        (f"Tempo totale: {format_total_time (sum (self .answer_times ))}",WHITE ),
        ]
        y =175 
        for text_value ,colore in lines :
            self .draw_text_shadow (self .font_medium ,text_value ,colore ,center =(CANVAS_WIDTH //2 ,y ))
            y +=60 

        y_publish =y +15 
        domanda =self ._render_cached (self .font_medium ,"Vuoi pubblicare questo risultato sulla classifica online?",WHITE )
        self .screen .blit (domanda ,domanda .get_rect (center =(CANVAS_WIDTH //2 ,y_publish )))
        nota =self ._render_cached (self .font_tiny ,f"* Verranno pubblicati solo il nome del profilo ({self .current_profile }) e il personaggio scelto.",GRAY )
        self .screen .blit (nota ,nota .get_rect (center =(CANVAS_WIDTH //2 ,y_publish +42 )))

        y_btn =y_publish +100 
        btn_w =340 
        gap =60 
        start_x =CANVAS_WIDTH //2 -(btn_w *2 +gap )//2 
        for i ,(label ,action )in enumerate ([("SÌ, PUBBLICA","yes"),("NO","no")]):
            bx =start_x +i *(btn_w +gap )
            btn_rect =pygame .Rect (bx ,y_btn ,btn_w ,70 )
            hovered =btn_rect .collidepoint (mx ,my )
            pygame .draw .rect (self .screen ,(80 ,90 ,100 )if hovered else (60 ,60 ,70 ),btn_rect ,border_radius =9 )
            pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 if hovered else 1 ,border_radius =9 )
            txt =self ._render_cached (self .font_small ,label ,WHITE )
            self .screen .blit (txt ,txt .get_rect (center =btn_rect .center ))
            if action =="yes":
                self .challenge_yes_rect =btn_rect 
            else :
                self .challenge_no_rect =btn_rect 

        hint =self ._render_cached (self .font_tiny ,"Dopo la scelta tornerai al menu principale.",GRAY )
        self .screen .blit (hint ,hint .get_rect (center =(CANVAS_WIDTH //2 ,y_btn +112 )))

    def _choice_button_rects (self ):
        options =self ._choice_options ()
        n =len (options )
        btn_w ,btn_h ,gap =240 ,92 ,60 
        total =n *btn_w +(n -1 )*gap 
        x0 =(CANVAS_WIDTH -total )//2 
        y0 =232 -btn_h //2 
        return [pygame .Rect (x0 +i *(btn_w +gap ),y0 ,btn_w ,btn_h )for i in range (n )]

    def _draw_choice_buttons (self ):
        mx ,my =self ._mouse_pos ()
        options =self ._choice_options ()
        rects =self ._choice_button_rects ()
        self .choice_rects =rects 
        for i ,(label ,_value )in enumerate (options ):
            r =rects [i ]
            selected =self .choice_cursor ==i 
            hovered =r .collidepoint (mx ,my )
            if selected :
                bg =(100 ,150 ,220 )
            elif hovered :
                bg =(80 ,80 ,90 )
            else :
                bg =(60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg ,r ,border_radius =12 )
            if selected or hovered :
                pygame .draw .rect (self .screen ,GOLD ,r ,3 ,border_radius =12 )
            txt =self ._render_cached (self .font_medium ,label ,WHITE )
            self .screen .blit (txt ,txt .get_rect (center =r .center ))

    def draw_game (self ):
        shake =(0 ,0 )
        boss_shaking =self .boss_active and self .boss_phase =="shake"
        if self .hit_timer >0 or boss_shaking :
            shake =(random .randint (-9 ,9 ),random .randint (-7 ,7 ))
            self .screen .blit (self .game_bg ,shake )
        else :
            self .screen .blit (self .game_bg ,(0 ,0 ))

        if self .scene_npcs :
            now_npc =pygame .time .get_ticks ()
            for npc in self .scene_npcs :
                if self .scene_phase =="exit":
                    frame =npc ["walk"][npc ["walk_idx"]]
                    img =pygame .transform .flip (frame ,True ,False )if npc ["flip_out"]else frame 
                elif self .scene_phase =="enter":
                    walk =npc ["walk"]
                    npc ["walk_idx"]=(now_npc //120 )%len (walk )
                    frame =walk [npc ["walk_idx"]]
                    img =pygame .transform .flip (frame ,True ,False )if npc ["flip_in"]else frame 
                else :
                    frame =self .npc_idle_frame (npc ,now_npc )
                    img =pygame .transform .flip (frame ,True ,False )if npc ["flip_in"]else frame 
                nx =npc ["x"]
                ny =CANVAS_HEIGHT //2 -img .get_height ()//2 +195 +npc ["y_off"]
                self .screen .blit (img ,(nx ,ny ))

        if self .character_entry :
            elapsed =pygame .time .get_ticks ()-self .character_entry_start 
            frame_idx =(elapsed //120 )%4 
            data =self .char_data .get (self .config_gender ,self .char_data ["F"])
            char_img =data ["run"][frame_idx ]
            if self .player_in_dir =="dx":
                char_img =pygame .transform .flip (char_img ,True ,False )
            cw ,ch =char_img .get_size ()
            base_y =CANVAS_HEIGHT //2 -ch //2 
            wy =base_y +195 
            self .screen .blit (char_img ,(self .character_entry_x ,wy ))
            if self .story_fade_alpha >0 :
                fade_surf =self ._overlay
                fade_surf .set_alpha (int (self .story_fade_alpha ))
                fade_surf .fill (self .story_fade_color )
                self .screen .blit (fade_surf ,(0 ,0 ))
            return 
        if self .story_fade_alpha >0 :
            fade_surf =self ._overlay
            fade_surf .set_alpha (int (self .story_fade_alpha ))
            fade_surf .fill (self .story_fade_color )
            self .screen .blit (fade_surf ,(0 ,0 ))
            return 

        wx =self .player_stand_x +shake [0 ]
        data =self .char_data .get (self .config_gender ,self .char_data ["F"])
        is_idle =not self .player_hit and not ((self .question_active and self .input_utente )or self .zap_timer >0 )
        if self .player_shake :
            char_img =data ["shake"]
        elif self .player_hit :
            char_img =data ["hit"]
        elif (self .question_active and self .input_utente )or self .zap_timer >0 :
            char_img =data ["charge"]
        else :
            frame_idx =(pygame .time .get_ticks ()//400 )%2 
            char_img =data ["idle"][frame_idx ]
        if self .player_flip :
            char_img =pygame .transform .flip (char_img ,True ,False )
        cw ,ch =char_img .get_size ()
        base_y =CANVAS_HEIGHT //2 -ch //2 
        wy =base_y +195 +shake [1 ]
        if is_idle and hasattr (self ,'idle_h')and ch <self .idle_h :
            wy +=(self .idle_h -ch )-(self .idle_h //2 -ch //2 )
        base_h =self .idle_h if hasattr (self ,'idle_h')else ch 
        wy_monster =CANVAS_HEIGHT //2 -base_h //2 +255 +52 +self .monster_y_offset 
        self .screen .blit (char_img ,(wx ,wy ))

        if self .question_active and self .input_utente :
            wand_x =wx +cw -45 if self .player_flip else wx +45 
            glow_x ,glow_y =wand_x ,wy +60 
            base_col =(235 ,220 ,255 )if self .config_gender =="F"else (220 ,255 ,220 )
            t =pygame .time .get_ticks ()
            radius =18 +int (6 *abs ((t %600 )/300 -1 ))
            for layer ,r in self ._get_glow (radius ,base_col ):
                self .screen .blit (layer ,(glow_x -r ,glow_y -r ))

        if self .scene_phase is None and self .boss_active and self .boss_phase in ("entrance","fight","defeated"):
            boss_img =None 
            boss_alpha =None 
            if self .boss_phase =="defeated":
                elapsed_def =pygame .time .get_ticks ()-self .boss_defeated_start 
                if elapsed_def <1500 :
                    boss_img =self .boss_defeated_img 
                else :
                    fade_elapsed =elapsed_def -1500 
                    alpha =max (0 ,255 -int (fade_elapsed /1500 *255 ))
                    if alpha >0 :
                        boss_img =self .boss_defeated_img 
                        boss_alpha =alpha 
            elif self .boss_hit :
                boss_img =self .boss_hit_img 
            else :
                boss_img =self .boss_frames [self .boss_anim_frame %len (self .boss_frames )]
            if boss_img :
                bw ,bh =boss_img .get_size ()
                boss_draw_x =self .boss_x +shake [0 ]
                boss_draw_y =wy_monster -(bh -322 )+28 
                if boss_alpha is not None :
                    self ._blit_faded (boss_img ,(boss_draw_x ,boss_draw_y ),boss_alpha )
                else :
                    self .screen .blit (boss_img ,(boss_draw_x ,boss_draw_y ))
        elif self .scene_phase is None and self .monster_hit :
            elapsed =pygame .time .get_ticks ()-self .monster_fade_start 
            if elapsed <self .monster_hit_delay :
                self .screen .blit (self .monster_img ,(self .monster_x +shake [0 ],wy_monster ))
            else :
                fade_elapsed =elapsed -self .monster_hit_delay 
                alpha =max (0 ,255 -int (fade_elapsed /500 *255 ))
                if alpha >0 :
                    self ._blit_faded (self .monster_img ,(self .monster_x +shake [0 ],wy_monster ),alpha )
        elif self .scene_phase is None :
            n_frames =len (self .monster_frames )
            self .monster_anim_frame =(pygame .time .get_ticks ()//self .monster_anim_speed )%n_frames 
            self .screen .blit (self .monster_frames [self .monster_anim_frame ],(self .monster_x +shake [0 ],wy_monster ))

        if self .zap_timer >0 :
            start_x ,start_y =(wx +cw -45 )if self .player_flip else (wx +45 ),wy +60 
            if self .zap_reverse :
                end_x ,end_y =wx +cw //2 ,wy +ch //2 
            elif self .boss_active and self .boss_phase in ("entrance","fight","defeated"):
                bw =self .boss_hit_img .get_width ()if self .boss_hit_img else 100 
                bh =self .boss_hit_img .get_height ()if self .boss_hit_img else 100 
                boss_draw_y =wy_monster -(bh -322 )+28 
                end_x ,end_y =self .boss_x +bw //2 ,boss_draw_y +bh //2 
            else :
                end_x ,end_y =self .monster_x +150 ,wy_monster +self .char_h //2 
            mid_x =(start_x +end_x )//2 
            segments =8 
            for offset in range (-4 ,5 ,2 ):
                points =[(start_x ,start_y )]
                for i in range (1 ,segments ):
                    t =i /segments 
                    x =start_x +(end_x -start_x )*t +random .randint (-45 ,45 )
                    y =start_y +(end_y -start_y )*t +random .randint (-60 ,60 )+offset *4 
                    points .append ((x ,y ))
                points .append ((end_x ,end_y ))
                width =4 if abs (offset )<=2 else 2 
                alpha =max (100 ,255 -abs (offset )*40 )
                col =(255 ,255 ,int (255 *self .zap_timer /12 ))if abs (offset )<=2 else (100 ,100 ,255 )
                pygame .draw .lines (self .screen ,col ,False ,points ,width )

        segno =get_operation_symbol (self .operation if hasattr (self ,'operation')else None )
        three =self ._plus_three_active ()
        if self .scene_phase is None :
            missing =getattr (self ,'missing_operand',None )
            if getattr (self ,'inequality_value',None )is not None :
                sym =self .inequality_symbol 
                ineq_val =self .inequality_value 
                if three and self ._mixed_active ():
                    s1 =get_operation_symbol (self .op1 )
                    s2 =get_operation_symbol (self .op2 )
                    domanda_text =f"{self .a }  {s1 }  {self .b }  {s2 }  {self .c }  {sym }  {ineq_val }"
                elif three :
                    domanda_text =f"{self .a }  {segno }  {self .b }  {segno }  {self .c }  {sym }  {ineq_val }"
                else :
                    domanda_text =f"{self .a }  {segno }  {self .b }  {sym }  {ineq_val }"
            elif three :
                if self ._mixed_active ():
                    s1 =get_operation_symbol (self .op1 )
                    s2 =get_operation_symbol (self .op2 )
                    res_display =mixed_result (self .a ,self .op1 ,self .b ,self .op2 ,self .c )
                    if missing =="a":
                        domanda_text =f"...  {s1 }  {self .b }  {s2 }  {self .c }  =  {res_display }"
                    elif missing =="b":
                        domanda_text =f"{self .a }  {s1 }  ...  {s2 }  {self .c }  =  {res_display }"
                    elif missing =="c":
                        domanda_text =f"{self .a }  {s1 }  {self .b }  {s2 }  ...  =  {res_display }"
                    else :
                        domanda_text =f"{self .a }  {s1 }  {self .b }  {s2 }  {self .c }  =  ?"
                else :
                    res_display =calculate_result3 (self .a ,self .b ,self .c ,self .operation ,getattr (self ,'integer_result',True ))
                    if missing =="a":
                        domanda_text =f"...  {segno }  {self .b }  {segno }  {self .c }  =  {res_display }"
                    elif missing =="b":
                        domanda_text =f"{self .a }  {segno }  ...  {segno }  {self .c }  =  {res_display }"
                    elif missing =="c":
                        domanda_text =f"{self .a }  {segno }  {self .b }  {segno }  ...  =  {res_display }"
                    else :
                        domanda_text =f"{self .a }  {segno }  {self .b }  {segno }  {self .c }  =  ?"
            elif missing =="a":
                res_display =calculate_result (self .a ,self .b ,self .operation ,getattr (self ,'integer_result',True ))
                domanda_text =f"...  {segno }  {self .b }  =  {res_display }"
            elif missing =="b":
                res_display =calculate_result (self .a ,self .b ,self .operation ,getattr (self ,'integer_result',True ))
                domanda_text =f"{self .a }  {segno }  ...  =  {res_display }"
            else :
                domanda_text =f"{self .a }  {segno }  {self .b }  =  ?"
        else :
            domanda_text =""
        ombra =self ._render_cached (self .font_large ,domanda_text ,(30 ,30 ,30 ))
        domanda =self ._render_cached (self .font_large ,domanda_text ,WHITE )
        rect =domanda .get_rect (center =(CANVAS_WIDTH //2 ,120 ))
        for dx ,dy in [(-2 ,-2 ),(-2 ,0 ),(-2 ,2 ),(0 ,-2 ),(0 ,2 ),(2 ,-2 ),(2 ,0 ),(2 ,2 )]:
            self .screen .blit (ombra ,(rect .x +dx ,rect .y +dy ))
        self .screen .blit (domanda ,rect )

        if self .question_active :
            if self ._choice_mode_active ():
                self ._draw_choice_buttons ()
        if self .question_active and not self ._choice_mode_active ():
            txt_only =self ._render_cached (self .font_input ,self .input_utente ,WHITE )
            tw =txt_only .get_width ()
            cursor_visible =pygame .time .get_ticks ()%1000 <500
            cursor_char ="|"if cursor_visible else " "
            cur_surf =self ._render_cached (self .font_input ,cursor_char ,WHITE )
            cw =cur_surf .get_width ()
            total_w =tw +cw
            box_center_x =CANVAS_WIDTH //2
            txt_x =box_center_x -total_w //2
            input_rect =pygame .Rect (txt_x ,232 -txt_only .get_height ()//2 ,total_w ,txt_only .get_height ())
            box_rect =input_rect .inflate (60 ,24 )
            box_rect .width =max (box_rect .width ,180 )
            box_rect .centerx =box_center_x 
            pygame .draw .rect (self .screen ,(40 ,40 ,60 ),box_rect ,border_radius =12 )
            pygame .draw .rect (self .screen ,(100 ,100 ,180 ),box_rect ,2 ,border_radius =12 )
            ombra =self ._render_cached (self .font_input ,self .input_utente ,(30 ,30 ,30 ))
            self .screen .blit (ombra ,(txt_x +2 ,232 -txt_only .get_height ()//2 +2 ))
            self .screen .blit (txt_only ,(txt_x ,232 -txt_only .get_height ()//2 ))
            if cursor_visible :
                self .screen .blit (cur_surf ,(txt_x +tw ,232 -cur_surf .get_height ()//2 ))

        if not self .level_is_scene :
            if self .mode =="auto":
                stato_txt =f"Livello {self .level +1 }/{self .num_story_levels }"
                mode_txt ="Storia"
            else :
                stato_txt =f"Domanda {self .questions_asked }/{self .total_questions }"
                mode_txt ="Allenamento"
            mode_surf =self ._render_cached (self .font_tiny ,mode_txt ,WHITE )
            stato_surf =self ._render_cached (self .font_tiny ,stato_txt ,WHITE )
            y_top =30
            self .draw_text_shadow (self .font_tiny ,mode_txt ,WHITE ,(30 ,y_top ))
            sx_stato =30 +mode_surf .get_width ()+30
            self .draw_text_shadow (self .font_tiny ,stato_txt ,WHITE ,(sx_stato ,y_top ))

            for i in range (WIZARD_LIVES ):
                cx =CANVAS_WIDTH -105 -i *75 
                img =self .heart_red if i <self .lives else self .heart_grey 
                self .screen .blit (img ,(cx -25 ,45 ))

        if self .question_active :
            bar_w =600 
            bar_h =24 
            bar_x =(CANVAS_WIDTH -bar_w )//2 
            bar_y =CANVAS_HEIGHT -67 
            pygame .draw .rect (self .screen ,(60 ,60 ,80 ),(bar_x ,bar_y ,bar_w ,bar_h ),border_radius =12 )
            timer_progresso =self .boss_progress if (self .boss_active and self .boss_phase =="fight")else self .monster_progress 
            rimanente =1.0 -timer_progresso 
            if rimanente >0.4 :
                col_bar =(0 ,200 ,80 )
            elif rimanente >0.2 :
                col_bar =(220 ,200 ,0 )
            else :
                col_bar =(220 ,50 ,50 )
            if rimanente >0 :
                w =int (bar_w *rimanente )
                if w >0 :
                    pygame .draw .rect (self .screen ,col_bar ,(bar_x ,bar_y ,w ,bar_h ),border_radius =8 )

            time_text =self ._render_cached (self .font_small ,f"{self .timeout_limit *(1 -timer_progresso ):.0f}s",WHITE )
            rect =time_text .get_rect (midleft =(bar_x +bar_w +22 ,bar_y +bar_h //2 ))
            ombra_t =self ._render_cached (self .font_small ,f"{self .timeout_limit *(1 -timer_progresso ):.0f}s",(30 ,30 ,30 ))
            self .screen .blit (ombra_t ,(rect .x +2 ,rect .y +2 ))
            self .screen .blit (time_text ,rect )

        if self .scene_phase is None and not self .question_active and self .feedback is not None :
            overlay =self ._overlay
            overlay .set_alpha (80 )
            overlay .fill (BLACK )
            self .screen .blit (overlay ,(0 ,0 ))

            if self .feedback :
                fb =self ._render_cached (self .font_large ,"CORRETTO!",GREEN )
                prossimo =self ._render_cached (self .font_small ,"Prossima domanda...",WHITE )
            else :
                fb =self ._render_cached (self .font_large ,f"SBAGLIATO! Era {self .expected_result }",RED )
                prossimo =self ._render_cached (self .font_small ,"Premi INVIO per continuare",WHITE )
            rect =fb .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT //2 -45 ))
            ombra_fb =self ._render_cached (self .font_large ,"CORRETTO!"if self .feedback else f"SBAGLIATO! Era {self .expected_result }",(30 ,30 ,30 ))
            self .screen .blit (ombra_fb ,(rect .x +2 ,rect .y +2 ))
            self .screen .blit (fb ,rect )
            rect =prossimo .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT //2 +45 ))
            ombra_pro =self ._render_cached (self .font_small ,"Prossima domanda..."if self .feedback else "Premi INVIO per continuare",(30 ,30 ,30 ))
            self .screen .blit (ombra_pro ,(rect .x +2 ,rect .y +2 ))
            self .screen .blit (prossimo ,rect )

        if self .monster_hit :
            elapsed =pygame .time .get_ticks ()-self .monster_fade_start 
            white_alpha =max (0 ,150 -int (elapsed /200 *150 ))
            if white_alpha >0 :
                flash =self ._overlay
                flash .set_alpha (white_alpha )
                flash .fill (WHITE )
                self .screen .blit (flash ,(0 ,0 ))

        if self .hit_timer >0 :
            alpha =int (120 *self .hit_timer /12 )
            flash =self ._overlay
            flash .set_alpha (alpha )
            flash .fill (RED )
            self .screen .blit (flash ,(0 ,0 ))

        if self .heart_reward_active :
            elapsed =pygame .time .get_ticks ()-self .heart_reward_start 
            duration =800 
            if elapsed <duration :
                progress =elapsed /duration 
                alpha =int (255 *min (1.0 ,progress *4 )*max (0 ,1.0 -progress ))
                rise =int (180 *progress )
                hx =self .monster_x +97 
                hy =wy_monster -rise 
                self ._blit_faded (self .heart_red ,(hx ,hy ),alpha )
            else :
                self .heart_reward_active =False 

        if self .scene_phase =="dialogue"and (self .scene_npcs or (self .scene_data and self .scene_data .get ("dialogues"))):
            self .draw_speech_bubble ()

        if self .debug :
            label =self ._render_cached (self .font_debug ,"DEBUG ON",(0 ,255 ,255 ))
            rect =label .get_rect (bottomright =(CANVAS_WIDTH -22 ,CANVAS_HEIGHT -22 ))
            bg_l =rect .inflate (24 ,12 )
            pygame .draw .rect (self .screen ,(10 ,10 ,20 ),bg_l )
            pygame .draw .rect (self .screen ,(0 ,255 ,255 ),bg_l ,1 )
            self .screen .blit (label ,rect )
            dx ,dy =30 ,120 
            segno_debug =get_operation_symbol (self .operation )
            lines =[
            "DEBUG",
            f"Modalità: {'Storia'if self .mode =='auto'else 'Allenamento'}",
            f"Livello storia: {self .level +1 }/{self .num_story_levels }  (effettivo: {self .effective_level ()+1 }/{len (self .levels )})"if self .mode =='auto'else "Livello: -",
            f"Difficoltà: {self .difficulty_position }/{self .max_difficulty_position ()}"if self .mode =='auto'else "Difficoltà: -",
            f"Musica: {self .current_music }  {os .path .basename (self .music_files .get (self .current_music ,''))}  {max (0 ,(pygame .time .get_ticks ()-self ._music_start_tick )//1000 )}s",
            f"Progresso mostro: {(self .boss_progress if (self .boss_active and self .boss_phase =='fight')else self .monster_progress ):.2f}"+(f"  Tempo: {(pygame .time .get_ticks ()-self .question_start )/1000 :.1f}s"if self .question_active else ""),
            f"Boss: {'attivo'if self .boss_active else 'no'}"+(f"  fase: {self .boss_phase }  colpi: {self .boss_questions_asked }/{self .boss_total_questions }"if self .boss_active else ""),
            f"Domanda attiva: {self .question_active }",
            f"Feedback: {self .feedback }",
            f"Game over: {self .game_over }",
            f"Vite: {self .lives }",
            f"Domande: {self .questions_asked }/{self .total_questions if self .mode =='fixed'else self .questions_per_level }",
            f"Risposte consecutive: {self .consecutive_correct }",
            f"Tempo medio: {sum (self .answer_times )/len (self .answer_times ):.1f}s"if self .answer_times else "Tempo medio: --",
            f"Timeout: {self .timeout_limit }s"+(f" (iniziale {self .initial_timeout_limit }s)"if self .mode =='auto'else ""),
            f"Operandi: {self .a } {segno_debug } {self .b }",
            f"Operandi precedenti: {self .prev_a } {segno_debug } {self .prev_b }",
            f"Risultato: {self .expected_result }",
            f"Risultato minimo/massimo: {self .config .get ('risultato_minimo',0)if self .mode =='fixed'else '-'}/{self .config .get ('risultato_massimo',199)if self .mode =='fixed'else '-'}",
            (f"Riporto: {int (self .levels [self .effective_level ()].get ('carry',0 )*100 )if self .mode =='auto'else self .config .get ('riporto',0 )}%" +(f"  has:{needs_carry (self .a ,self .b )}"if self .operation =='addizione'else "")if self .operation =='addizione'else "Riporto: N/A"),
            (f"Prestito: {int (self .levels [self .effective_level ()].get ('borrow',0 )*100 )if self .mode =='auto'else self .config .get ('prestito',0 )}%" +(f"  has:{needs_borrow (self .a ,self .b )}"if self .operation =='sottrazione'else "")if self .operation =='sottrazione'else "Prestito: N/A"),
            f"Fallback: {'SI'if getattr (self ,'_operands_fallback',False )else 'NO'}",
            f"Pool A: {format_pool_compact (self .levels [self .effective_level ()]['pool_a'])if self .mode =='auto'else format_pool_compact (self .pool_a )}",
            f"Pool B: {format_pool_compact (self .levels [self .effective_level ()]['pool_b'])if self .mode =='auto'else format_pool_compact (self .pool_b )}",
            f"Min: {self .levels [self .effective_level ()].get ('min_value')if self .mode =='auto'else '-'}"+"   "+f"Max: {self .levels [self .effective_level ()].get ('max_value')if self .mode =='auto'else '-'}",
            f"Coda rinforzo: {list (self .reinforcement_queue )}",
            ]
            bg =pygame .Surface ((500 ,len (lines )*24 +15 ))
            bg .set_alpha (200 )
            bg .fill ((10 ,10 ,20 ))
            self .screen .blit (bg ,(dx -7 ,dy -7 ))
            for line in lines :
                surf =self ._render_cached (self .font_debug ,line ,(0 ,255 ,255 ))
                rect =surf .get_rect (topleft =(dx ,dy ))
                self .screen .blit (surf ,rect )
                dy +=24 

    def _story_timeout_would_drop (self ):
        # True se, al termine di questo livello, il timeout va abbassato di 1s.
        # Condivisa da disegno e avanzamento per tenere allineati messaggio ed effetto.
        if self .tutorial_active or self .is_last_story_level ():
            return False 
        if not getattr (self ,"story_timeout_reduction",True ):
            return False 
        if self .timeout_limit <=MIN_STORY_TIMEOUT :
            return False 
        richieste =5 +self .level 
        recent_times =self .monster_times [-richieste :]
        if not recent_times :
            return False 
        average =sum (recent_times )/len (recent_times )
        return average <self .timeout_limit /2 

    def _advance_level_complete (self ):
        if self .tutorial_active :
            self .end_tutorial ()
            return 
        drop_timeout =self ._story_timeout_would_drop ()
        if self .is_last_story_level ():
            next_lv =self .num_story_levels 
            self .story_completed [self .config_story_operation ]=True 
        else :
            self .level +=1 
            next_lv =self .level 
        op =self .config_story_operation 
        if next_lv >self .story_progress .get (op ,0 ):
            self .story_progress [op ]=next_lv 
            self .set_initial_level (self .initial_level )
            self .save_profile_config ()
        if drop_timeout :
            self .timeout_limit =max (MIN_STORY_TIMEOUT ,self .timeout_limit -1 )
        self .return_to_game =True 
        self .player_exit_start =pygame .time .get_ticks ()
        self .player_exit_x =112 
        self .state =GAME_STATE_PLAYER_EXIT

    def _restore_story (self ):
        self .story_entries =[]
        for src in (data_path ,resource_path ):
            story_path =src ("data/story.json")
            if os .path .exists (story_path ):
                data =load_json_file (story_path )
                if isinstance (data ,list ):
                    self .story_entries =data 
                if self .story_entries :
                    break 
        self .num_story_levels =sum (1 for e in self .story_entries if normalize_story_entry (e ) .get ("type")=="level")

    def start_tutorial (self ):
        entries =[]
        for src in (data_path ,resource_path ):
            path =src ("data/tutorial.json")
            if os .path .exists (path ):
                loaded =load_json_file (path )
                if isinstance (loaded ,list )and loaded :
                    entries =loaded 
                    break 
        if not entries :
            self .state =GAME_STATE_MENU
            return 
        mode_before =self .mode 
        self .reset_game_state ()
        self ._mode_before_tutorial =mode_before 
        self .tutorial_active =True 
        self .mode ="auto"
        self .level =0 
        self .lives =WIZARD_LIVES 
        self .game_over =False 
        self .is_correct =0 
        self .timeout_limit =self .auto_timeout 
        self ._tutorial_passed =False 
        self .stats ={}
        self .answer_times =[]
        self .wrong_questions =[]
        self .current_block =[]
        self .reinforcement_queue .clear ()
        self .story_entries =entries 
        self .num_story_levels =sum (1 for e in entries if normalize_story_entry (e ) .get ("type")=="level")
        self .story_idx =0 
        self .return_to_game =False 
        self .player_exit_retry =False 
        self .player_exit_reset_timeout =False 
        self .story_fade_alpha =255 
        self .story_fade_color =(0 ,0 ,0 ) 
        self .game_bg =self .bg 
        self .show_story ()

    def end_tutorial (self ):
        self .tutorial_active =False 
        self .mode =self ._mode_before_tutorial 
        self .game_over =False 
        self .reinforcement_queue .clear ()
        self .current_block =[]
        self .wrong_questions =[]
        self .stats ={}
        self .answer_times =[]
        self ._tutorial_passed =False 
        self ._restore_story ()
        self .story_idx =0 
        self .state =GAME_STATE_MENU

    def _exit_to_menu (self ):
        if self .tutorial_active :
            self .end_tutorial ()
        else :
            self ._go_to_menu ()

    def _go_to_menu (self ):
        if not self .plus_unlocked and all (bool (v )for v in self .story_completed .values ()):
            self .start_celebration ()
        else :
            self .state =GAME_STATE_MENU

    def _player_exit_to_menu (self ):
        self .player_out_dir ="dx"
        self .player_exit_retry =False
        self .player_exit_reset_timeout =False
        self .player_exit_to_menu =True
        self .player_exit_start =pygame .time .get_ticks ()
        if hasattr (self ,'player_stand_x'):
            self .player_exit_x =self .player_stand_x
        else :
            self .player_exit_x =112
        self .state =GAME_STATE_PLAYER_EXIT

    def start_celebration (self ):
        self .plus_unlocked =True
        self .save_profile_config ()
        if self .current_music =="level":
            self .switch_music ("background")
        self .celebration_start =pygame .time .get_ticks ()
        self ._celeb_pendant_imgs ={}
        for element in STORY_ELEMENTS .values ():
            img =safe_load_image (resource_path (os .path .join ("graphics","misc","pendant_%s.png"%element )))
            self ._celeb_pendant_imgs [element ]=scale_to_fit (img ,(130 ,130 ))
        big =safe_load_image (resource_path (os .path .join ("graphics","misc","pendant.png")))
        self ._celeb_pendant_big =scale_to_fit (big ,(200 ,200 ))
        try :
            pygame .mixer .music .set_volume (self .music_volume /100 )
        except pygame .error :
            pass
        self .celebration_exit_start =None
        self .state =GAME_STATE_CELEBRATION

    def finish_celebration (self ):
        if self .celebration_exit_start is None :
            self .celebration_exit_start =pygame .time .get_ticks ()

    def update_celebration (self ):
        if self .celebration_exit_start is not None :
            if pygame .time .get_ticks ()-self .celebration_exit_start >=5200 :
                self .state =GAME_STATE_MENU

    def draw_celebration (self ):
        now =pygame .time .get_ticks ()
        t =now -self .celebration_start
        self .screen .blit (self .bg_options ,(0 ,0 ))
        overlay =self ._overlay
        overlay .set_alpha (min (200 ,int (200 *t /1200 )))
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))
        center =(CANVAS_WIDTH //2 ,500 )

        data =self .char_data .get (self .config_gender ,self .char_data ["F"])
        if self .celebration_exit_start is not None :
            et =now -self .celebration_exit_start
            frame_idx =(et //200 )%4
            run_img =data ["run"][frame_idx ]
            prog =min (et /4000 ,1.0 )
            wx =self .player_stand_x +(CANVAS_WIDTH +300 -self .player_stand_x )*prog
            cw ,ch =run_img .get_size ()
            base_y =CANVAS_HEIGHT //2 -ch //2
            wy =base_y +195
            self .screen .blit (run_img ,(wx ,wy ))
            if et >4000 :
                a =min (255 ,int (255 *(et -4000 )/1200 ))
                overlay .set_alpha (a )
                self .screen .blit (overlay ,(0 ,0 ))
            return

        if t <1600 :
            progress =min (t /1600 ,1.0 )
            wx =-150 +(self .player_stand_x +150 )*progress
            frame_idx =(t //120 )%4
            char_img =data ["run"][frame_idx ]
        else :
            wx =self .player_stand_x
            char_img =data ["charge"]
        cw ,ch =char_img .get_size ()
        base_y =CANVAS_HEIGHT //2 -ch //2
        wy =base_y +195
        self .screen .blit (char_img ,(wx ,wy ))

        if t >=1600 :
            glow_x ,glow_y =wx +45 ,wy +60
            base_col =(235 ,220 ,255 )if self .config_gender =="F"else (220 ,255 ,220 )
            radius =18 +int (6 *abs ((now %600 )/300 -1 ))
            for layer ,r in self ._get_glow (radius ,base_col ):
                self .screen .blit (layer ,(glow_x -r ,glow_y -r ))

        if t >=2200 :
            order_keys =["moltiplicazione","addizione","sottrazione","divisione"]
            corners =[(210 ,210 ),(1710 ,210 ),(210 ,880 ),(1710 ,880 )]
            for i ,opkey in enumerate (order_keys ):
                element =STORY_ELEMENTS [opkey ]
                img =self ._celeb_pendant_imgs [element ]
                if t <3000 :
                    base_x =corners [i ][0 ]+random .randint (-14 ,14 )
                    base_y =corners [i ][1 ]+random .randint (-14 ,14 )
                elif t <5000 :
                    p =(t -3000 )/2000
                    ease =p*p
                    base_x =corners [i ][0 ]+(center [0 ]-corners [i ][0 ])*ease
                    base_y =corners [i ][1 ]+(center [1 ]-corners [i ][1 ])*ease
                    base_x +=random .randint (-10 ,10 )
                    base_y +=random .randint (-10 ,10 )
                else :
                    fuse =min ((t -5000 )/1400 ,1.0 )
                    base_x ,base_y =center
                    scale =max (0.05 ,1 -fuse )
                    img =pygame .transform .scale (img ,(max (1 ,int (img .get_width ()*scale )),max (1 ,int (img .get_height ()*scale ))))
                    img .set_alpha (int (255 *(1 -fuse )))
                self .screen .blit (img ,img .get_rect (center =(base_x ,base_y )))
            if t >=5000 :
                fuse =min ((t -5000 )/1400 ,1.0 )
                size =max (1 ,int (180 *(0.4 +0.6 *fuse )))
                scaled =pygame .transform .scale (self ._celeb_pendant_big ,(size ,size ))
                scaled .set_alpha (int (255 *min (1 ,fuse *1.2 )))
                self .screen .blit (scaled ,scaled .get_rect (center =center ))

        if t >=6400 :
            a =min (255 ,int (255 *(t -6400 )/450 ))
            title =self ._render_cached (self .font_large ,"Congratulazioni!",GOLD ).copy ()
            title .set_alpha (a )
            self .screen .blit (title ,title .get_rect (center =(CANVAS_WIDTH //2 ,640 )))
            msg =self ._render_cached (self .font_medium ,"Hai ottenuto il ciondolo magico per sbloccare nuove sfide e avventure!",WHITE ).copy ()
            msg .set_alpha (a )
            self .screen .blit (msg ,msg .get_rect (center =(CANVAS_WIDTH //2 ,730 )))
            hint =self ._render_cached (self .font_small ,"(Invio per continuare)",GRAY ).copy ()
            hint .set_alpha (a )
            self .screen .blit (hint ,hint .get_rect (center =(CANVAS_WIDTH //2 ,820 )))

    def draw_tutorial_prompt (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"TUTORIAL",GOLD )
        rect =title .get_rect (center =(CANVAS_WIDTH //2 ,200 ))
        self .screen .blit (title ,rect )

        msg =self ._render_cached (self .font_medium ,"Vuoi seguire un breve tutorial?",WHITE )
        rect =msg .get_rect (center =(CANVAS_WIDTH //2 ,400 ))
        self .screen .blit (msg ,rect )

        hint =self ._render_cached (self .font_small ,"(Sì = INVIO  ·  No = ESC)",GRAY )
        rect =hint .get_rect (center =(CANVAS_WIDTH //2 ,500 ))
        self .screen .blit (hint ,rect )

        si_txt =self ._render_cached (self .font_medium ,"Sì",WHITE )
        si_rect =si_txt .get_rect (center =(CANVAS_WIDTH //2 -250 ,650 ))
        self .tutorial_si_rect =si_rect .inflate (60 ,26 )
        if self .tutorial_si_rect .collidepoint (mx ,my ):
            si_txt =self ._render_cached (self .font_medium ,"Sì",GOLD )
        self .screen .blit (si_txt ,si_rect )

        no_txt =self ._render_cached (self .font_medium ,"No",WHITE )
        no_rect =no_txt .get_rect (center =(CANVAS_WIDTH //2 +250 ,650 ))
        self .tutorial_no_rect =no_rect .inflate (60 ,26 )
        if self .tutorial_no_rect .collidepoint (mx ,my ):
            no_txt =self ._render_cached (self .font_medium ,"No",GOLD )
        self .screen .blit (no_txt ,no_rect )

    def draw_level_complete (self ):
        self .screen .blit (self .game_bg ,(0 ,0 ))
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        if self .tutorial_active :
            title_text ="TUTORIAL COMPLETATO"
        else :
            if self .mode =="auto":
                numero_livello =self .level +1
            else :
                numero_livello =self .effective_level ()+1
            title_text =f"LIVELLO {numero_livello } COMPLETATO"
        self .draw_text_shadow (self .font_title ,title_text ,GOLD ,center =(CANVAS_WIDTH //2 ,120 ))

        tot =len (self .monster_times )
        correct_count =self .stats .get (self .level ,{}).get ("corrette",0 )
        average =sum (self .monster_times )/tot if tot else 0 
        lines =[
        (f"Domande: {len (self .answer_times )}",WHITE ),
        (f"Corrette: {correct_count }",GREEN ),
        (f"Tempo medio: {average :.1f}s",WHITE ),
        (f"Tempo totale: {format_total_time (sum (self .monster_times ))}",WHITE ),
        ]
        if self ._story_timeout_would_drop ():
            lines .append (("Tempo medio eccellente! Timeout ridotto di 1s",YELLOW ))

        y =270 
        for text_value ,colore in lines :
            self .draw_text_shadow (self .font_medium ,text_value ,colore ,center =(CANVAS_WIDTH //2 ,y ))
            y +=69 

        self .draw_text_shadow (self .font_small ,"Premi INVIO per continuare",WHITE ,center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -120 ),offset =1 )

    def draw_story (self ):
        entry =self .story_entries [self .story_idx ]if self .story_idx <len (self .story_entries )else {}
        if self .story_phase =="exit"and self .story_is_level and self .story_from_bg is not None:
            bg_surf =self .story_from_bg
        elif self .story_next_bg is not None:
            bg_surf =self .story_next_bg
        elif self .story_is_level and self .story_phase =="exit":
            bg_surf =self .game_bg 
        else :
            bg_name =entry .get ("background",entry .get ("bg","game"))
            bg_surf =self ._get_bg (bg_name )or self .bg
        self .screen .blit (bg_surf ,(0 ,0 ))
        overlay =self ._overlay
        overlay .set_alpha (180 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        text_value =self .story_text_full [:self .story_characters_shown ]

        lines =text_value .split ("\n")
        x_margine =90 
        y =180 
        for line_text in lines :
            words =line_text .split ()
            if not words :
                y +=69 
                continue 
            line =""
            for word in words :
                test =line +" "+word if line else word 
                if self .story_font .size (test )[0 ]>CANVAS_WIDTH -x_margine *2 :
                    self .draw_text_shadow (self .story_font ,line ,WHITE ,midleft =(x_margine ,y ))
                    y +=69 
                    line =word 
                else :
                    line =test 
            if line :
                self .draw_text_shadow (self .story_font ,line ,WHITE ,midleft =(x_margine ,y ))
                y +=69 

        if self .story_phase =="show"and self .story_characters_shown >=len (self .story_text_full ):
            self .draw_text_shadow (self .font_small ,"Premi INVIO per continuare",WHITE ,center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -90 ),offset =1 )

        if self .story_object_img is not None and self .story_object_alpha >0 :
            obj_rect =self .story_object_img .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT //2 ))
            self ._blit_faded (self .story_object_img ,obj_rect .topleft ,self .story_object_alpha )

        if self .story_fade_alpha >0 :
            fade_surf =self ._overlay
            fade_surf .set_alpha (int (self .story_fade_alpha ))
            fade_surf .fill (self .story_fade_color )
            self .screen .blit (fade_surf ,(0 ,0 ))

    def draw_loading (self ):
        self .screen .blit (self .bg_options ,(0 ,0 ))
        elapsed =pygame .time .get_ticks ()-self .loading_start
        progress =min (elapsed /4000 ,1.0 )
        frame_idx =(elapsed //200 )%4
        data =self .char_data .get (self .config_gender ,self .char_data ["F"])
        char_img =data ["run"][frame_idx ]
        cw ,ch =char_img .get_size ()
        start_x =-cw
        end_x =CANVAS_WIDTH +300
        px =start_x +(end_x -start_x )*progress
        base_y =CANVAS_HEIGHT //2 -ch //2
        wy =base_y +195
        self .screen .blit (char_img ,(px ,wy ))
        self .draw_text_shadow (self .font_small ,"Caricamento in corso...",WHITE ,center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -45 ),offset =1 )

    def draw_player_exit (self ):
        if self .player_exit_retry :
            self .screen .blit (self .game_bg ,(0 ,0 ))
            overlay =self ._overlay
            overlay .set_alpha (200 )
            overlay .fill (BG_DARK )
            self .screen .blit (overlay ,(0 ,0 ))
        else :
            self .screen .blit (self .game_bg ,(0 ,0 ))
        for npc in self .scene_npcs :
            frame =self .npc_idle_frame (npc )
            img =pygame .transform .flip (frame ,True ,False )if npc ["flip_in"]else frame 
            nx =npc ["x"]
            ny =CANVAS_HEIGHT //2 -img .get_height ()//2 +195 +npc ["y_off"]
            self .screen .blit (img ,(nx ,ny ))
        elapsed =pygame .time .get_ticks ()-self .player_exit_start 
        progress =min (elapsed /4000 ,1.0 )
        frame_idx =(elapsed //200 )%4 
        data =self .char_data .get (self .config_gender ,self .char_data ["F"])
        char_img =data ["run"][frame_idx ]
        if self .player_out_dir =="sx":
            char_img =pygame .transform .flip (char_img ,True ,False )
        cw ,ch =char_img .get_size ()
        if self .player_exit_retry :
            start_x =CANVAS_WIDTH //2 -cw //2 
        else :
            start_x =self .player_stand_x 
        if self .player_out_dir =="dx":
            end_x =CANVAS_WIDTH +300 
        else :
            end_x =-300 
        self .player_exit_x =start_x +(end_x -start_x )*progress 
        base_y =CANVAS_HEIGHT //2 -ch //2 
        wy =base_y +195 
        self .screen .blit (char_img ,(self .player_exit_x ,wy ))

        status =self ._render_cached (self .font_small ,"Salvataggio in corso...",WHITE )
        self .screen .blit (status ,status .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -45 )))

    def draw_gameover (self ):
        self .screen .blit (self .game_bg ,(0 ,0 ))
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        if self .mode =="auto":
            self .draw_gameover_story ()
        elif self .mode =="challenge":
            self .draw_challenge_result ()
        else :
            self .draw_gameover_fixed ()

    def draw_gameover_story (self ):
        if self .lives <=0 or (self .boss_active and self .boss_phase =="fight"):
            self .draw_text_shadow (self .font_title ,"GAME OVER",RED ,center =(CANVAS_WIDTH //2 ,75 ))
        else :
            self .draw_text_shadow (self .font_large ,"PARTITA TERMINATA",GOLD ,center =(CANVAS_WIDTH //2 ,75 ))

        total_correct =sum (v ["corrette"]for v in self .stats .values ())
        total_wrong =sum (v ["sbagliate"]for v in self .stats .values ())
        completato =not (self .lives <=0 or (self .boss_active and self .boss_phase =="fight"))

        lines =[
        (f"Corrette: {total_correct }",GREEN ),
        (f"Sbagliate: {total_wrong }",RED ),
        (f"Livello raggiunto: {self .effective_level ()+1 }/{len (self .levels )}",WHITE ),
        ]
        if not completato :
            average_monster_time =sum (self .monster_times )/len (self .monster_times )if self .monster_times else 0 
            lines .append ((f"Tempo medio: {average_monster_time :.1f}s",WHITE ))
            lines .append ((f"Tempo totale: {format_total_time (sum (self .monster_times ))}",WHITE ))
        y =165 
        for text_value ,colore in lines :
            self .draw_text_shadow (self .font_medium ,text_value ,colore ,center =(CANVAS_WIDTH //2 ,y ))
            y +=62 

        data =self .char_data .get (self .config_gender ,self .char_data ["F"])
        char_img =data ["hit"]if (self .lives <=0 or (self .boss_active and self .boss_phase =="fight"))else data ["idle"][0 ]

        if self .lives <=0 or (self .boss_active and self .boss_phase =="fight"):
            text_value =f"{self .current_profile } si è impegnat-o-a- parecchio, ma gli Hop diventano man mano più impegnativi. Serve più allenamento!"
            m =self .config_gender =="M"
            text_value =re .sub (r'-([^-]+)-([^-]+)-',lambda g :g .group (1 )if m else g .group (2 ),text_value )
        else :
            text_value =f"Complimenti {self .current_profile }! Hai completato tutti i livelli!"
        lines =[]
        max_w =CANVAS_WIDTH -180 
        for word in text_value .split ():
            if not lines :
                lines .append (word )
            else :
                test =lines [-1 ]+" "+word 
                if self .font_small .size (test )[0 ]>max_w :
                    lines .append (word )
                else :
                    lines [-1 ]=test 

        msg_step =40 
        btn_h =54 
        char_y =y +30 
        char_h =char_img .get_height ()
        y_text =char_y +char_h +20 
        y_btn =y_text +(len (lines )-1 )*msg_step +60 
        bottom_limit =CANVAS_HEIGHT -24 
        if y_btn +btn_h >bottom_limit :
            shift =y_btn +btn_h -bottom_limit 
            char_y -=shift 
            y_text -=shift 
            y_btn -=shift 
            min_char_y =y -40 
            if char_y <min_char_y :
                reduce =min_char_y -char_y 
                char_y =min_char_y 
                char_h =max (1 ,char_h -reduce )
                new_w =max (1 ,int (char_img .get_width ()*char_h /char_img .get_height ()))
                char_img =pygame .transform .smoothscale (char_img ,(new_w ,char_h ))
                y_text =char_y +char_h +20 
                y_btn =y_text +(len (lines )-1 )*msg_step +60 

        char_x =CANVAS_WIDTH //2 -char_img .get_width ()//2 
        self .screen .blit (char_img ,(char_x ,char_y ))
        for line in lines :
            self .draw_text_shadow (self .font_tiny ,line ,WHITE ,center =(CANVAS_WIDTH //2 ,y_text ))
            y_text +=msg_step 

        mx ,my =self ._mouse_pos ()
        self .gameover_buttons ={}
        completato =not (self .lives <=0 or (self .boss_active and self .boss_phase =="fight"))
        if self .tutorial_active :
            btns =[("MENU PRINCIPALE","menu")]
        elif completato :
            btns =[("MENU PRINCIPALE","menu")]
        else :
            btns =[("RIPROVA","restart"),("RIPROVA TIMEOUT ORIG","restart_orig"),("MENU PRINCIPALE","menu")]
        gap =45 
        pad =30 
        font_btn =self .font_small 
        max_label_w =max (font_btn .size (label )[0 ]for label ,_ in btns )
        btn_w =max (350 ,max_label_w +2 *pad )
        if len (btns )*btn_w +(len (btns )-1 )*gap >CANVAS_WIDTH -120 :
            font_btn =self .font_tiny 
            max_label_w =max (font_btn .size (label )[0 ]for label ,_ in btns )
            btn_w =max (350 ,max_label_w +2 *pad )
        total_w =len (btns )*btn_w +(len (btns )-1 )*gap 
        start_x =CANVAS_WIDTH //2 -total_w //2 
        for i ,(label ,action )in enumerate (btns ):
            bx =start_x +i *(btn_w +gap )
            btn_rect =pygame .Rect (bx ,y_btn ,btn_w ,54 )
            hovered =btn_rect .collidepoint (mx ,my )
            bg_col =(80 ,90 ,100 )if hovered else (60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =9 )
            if hovered :
                pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 ,border_radius =9 )
            self .draw_text_shadow (font_btn ,label ,WHITE ,center =btn_rect .center )
            self .gameover_buttons [action ]=btn_rect 

    def draw_gameover_fixed (self ):
        if self .lives <=0 :
            self .draw_text_shadow (self .font_title ,"GAME OVER",RED ,center =(CANVAS_WIDTH //2 ,75 ))
        else :
            self .draw_text_shadow (self .font_title ,"PARTITA TERMINATA",GOLD ,center =(CANVAS_WIDTH //2 ,75 ))

        total_correct =sum (v ["corrette"]for v in self .stats .values ())
        total_wrong =sum (v ["sbagliate"]for v in self .stats .values ())
        average_time =sum (self .answer_times )/len (self .answer_times )if self .answer_times else 0 

        lines =[
        (f"Corrette: {total_correct }",GREEN ),
        (f"Sbagliate: {total_wrong }",RED ),
        (f"Vite rimaste: {self .lives }",YELLOW ),
        (f"Tempo medio: {average_time :.1f}s",WHITE ),
        (f"Tempo totale: {format_total_time (sum (self .answer_times ))}",WHITE ),
        ]
        y =165 
        for text_value ,colore in lines :
            self .draw_text_shadow (self .font_medium ,text_value ,colore ,center =(CANVAS_WIDTH //2 ,y ))
            y +=69 

        sessioni =self .load_sessions ()
        if sessioni :
            y +=21 
            self .draw_text_shadow (self .font_medium ,"Ultime sessioni:",GOLD ,center =(CANVAS_WIDTH //2 ,y ))
            y +=51 
            max_w =CANVAS_WIDTH -100 
            font_cache =getattr (self ,"_session_log_fonts",None )
            if font_cache is None :
                font_cache =self ._session_log_fonts ={}
            def _session_font (size ):
                if size not in font_cache :
                    font_cache [size ]=self .font_log if size ==SESSION_LOG_FONT_SIZE else pygame .font .Font (resource_path (FONT_PATH ),size )
                return font_cache [size ]
            for s in sessioni :
                font ,disp =fit_session_line (s ,max_w ,_session_font ,SESSION_LOG_FONT_SIZE ,SESSION_LOG_MIN_FONT_SIZE )
                self .draw_text_shadow (font ,disp ,(180 ,180 ,180 ),center =(CANVAS_WIDTH //2 ,y ))
                y +=36 

        mx ,my =self ._mouse_pos ()
        y =max (y +30 ,CANVAS_HEIGHT -150 )
        self .gameover_buttons ={}
        btns =[("MENU PRINCIPALE","menu")]if self .tutorial_active else [("RIPROVA","restart"),("MENU PRINCIPALE","menu")]
        btn_w =400 
        gap =45 
        total_w =len (btns )*btn_w +(len (btns )-1 )*gap 
        start_x =CANVAS_WIDTH //2 -total_w //2 
        for i ,(label ,action )in enumerate (btns ):
            bx =start_x +i *(btn_w +gap )
            btn_rect =pygame .Rect (bx ,y ,btn_w ,54 )
            hovered =btn_rect .collidepoint (mx ,my )
            bg_col =(80 ,90 ,100 )if hovered else (60 ,60 ,70 )
            pygame .draw .rect (self .screen ,bg_col ,btn_rect ,border_radius =9 )
            if hovered :
                pygame .draw .rect (self .screen ,GOLD ,btn_rect ,2 ,border_radius =9 )
            self .draw_text_shadow (self .font_small ,label ,WHITE ,center =btn_rect .center )
            self .gameover_buttons [action ]=btn_rect 

    def save_session (self ):
        if self .tutorial_active :
            return 
        total_correct =sum (v ["corrette"]for v in self .stats .values ())
        total_wrong =sum (v ["sbagliate"]for v in self .stats .values ())
        average_time =sum (self .answer_times )/len (self .answer_times )if self .answer_times else 0 
        now =datetime .now ().strftime ("%Y-%m-%d %H:%M")
        errori_txt =""
        for w in getattr (self ,"wrong_questions",[]):
            if errori_txt :
                errori_txt +=", "
            if len (w )>=7 :
                errori_txt +=format_wrong_entry_mixed (w [0 ],w [1 ],w [2 ],w [3 ],w [4 ],w [5 ])
            else :
                errori_txt +=format_wrong_entry (*w [:5 ])
        if errori_txt :
            errori_txt =" | Errori: "+errori_txt 
        if self .mode =="auto":
            line_text =f"{now } | Storia | {self .config_story_operation .capitalize ()} | Corrette: {total_correct } | Sbagliate: {total_wrong } | Livello: {self .effective_level ()+1 }/{len (self .levels )} | Tempo medio: {average_time :.1f}s | Tempo totale: {format_total_time (sum (self .answer_times ))}{errori_txt }"
        elif self .mode =="challenge":
            line_text =f"{now } | Sfida | {self .challenge_operation .capitalize ()} | Corrette: {total_correct } | Sbagliate: {total_wrong } | Domande: {self .questions_asked }/{self .total_questions } | Livello: {challenge_level_index (self .questions_asked ,self .total_questions ,len (self .levels ))+1 }/{len (self .levels )} | Tempo medio: {average_time :.1f}s | Tempo totale: {format_total_time (sum (self .answer_times ))}{errori_txt }"
        else :
            if self ._mixed_active ():
                segni =",".join (get_operation_symbol (op )for op in self ._enabled_mixed_ops ())
                op_txt =f"Operazioni Miste ({segni })"
            else :
                op_txt =self .operation .capitalize ()if hasattr (self ,'operation')else "Moltiplicazione"
            pool_a_txt =format_pool_compact (self .pool_a )
            pool_b_txt =format_pool_compact (self .pool_b )
            extra =""
            if self .operation =="divisione"and getattr (self ,'risultato_intero',True ):
                extra =" | Ris. intero: ON"
            line_text =f"{now } | Allenamento | {op_txt } | Corrette: {total_correct } | Sbagliate: {total_wrong } | Pool A: [{pool_a_txt }] | Pool B: [{pool_b_txt }] | Domande: {self .questions_asked }/{self .total_questions } | Tempo medio: {average_time :.1f}s | Tempo totale: {format_total_time (sum (self .answer_times ))}{extra }{errori_txt }"
        path =self .sessions_path ()
        try :
            with open (path ,"a",encoding ="utf-8")as f :
                f .write (line_text +"\n")
        except OSError as e :
            print (f"Warning: unable to write session file '{path }': {e }")

    def load_sessions (self ,limit =6 ):
        path =self .sessions_path ()
        if not os .path .exists (path ):
            return []
        try :
            with open (path ,"r",encoding ="utf-8")as f :
                lines =f .readlines ()
        except OSError as e :
            print (f"Warning: unable to read session file '{path }': {e }")
            return []
        ultime =[r .strip ()for r in lines if r .strip ()]
        if limit is None :
            return list (reversed (ultime ))
        return list (reversed (ultime [-limit :])) if limit >0 else []

    def _open_session_log (self ):
        self ._session_log_offset =0
        self .state =GAME_STATE_SESSION_LOG

    def _session_log_font (self ,size ):
        font_cache =getattr (self ,"_session_log_fonts",None )
        if font_cache is None :
            font_cache =self ._session_log_fonts ={}
        if size not in font_cache :
            font_cache [size ]=self .font_log if size ==SESSION_LOG_FONT_SIZE else pygame .font .Font (resource_path (FONT_PATH ),size )
        return font_cache [size ]

    def draw_session_log (self ):
        mx ,my =self ._mouse_pos ()
        overlay =self ._overlay
        overlay .set_alpha (200 )
        overlay .fill (BG_DARK )
        self .screen .blit (overlay ,(0 ,0 ))

        title =self ._render_cached (self .font_large ,"LOG SESSIONI",GOLD )
        self .screen .blit (title ,title .get_rect (center =(CANVAS_WIDTH //2 ,60 )))
        sub =self ._render_cached (self .font_small ,f"Profilo: {self .current_profile }",GRAY )
        self .screen .blit (sub ,sub .get_rect (center =(CANVAS_WIDTH //2 ,118 )))

        sessioni =self .load_sessions (limit =None )
        pane_x =40
        pane_w =CANVAS_WIDTH -80
        pane_top =184
        header_h =44
        row_h =42
        rows_top =pane_top +header_h +8
        bottom_y =CANVAS_HEIGHT -115
        visible =max (1 ,(bottom_y -rows_top )//row_h )
        pane_bottom =rows_top +visible *row_h
        offset =max (0 ,min (getattr (self ,"_session_log_offset",0 ),max (0 ,len (sessioni )-visible )))
        self ._session_log_offset =offset

        col_xs =[]
        acc =pane_x
        for ratio in SESSION_LOG_COL_RATIOS :
            col_xs .append (acc )
            acc +=int (pane_w *ratio )

        for i ,h in enumerate (SESSION_LOG_HEADERS ):
            surf =self ._render_cached (self .font_tiny ,h ,GOLD )
            self .screen .blit (surf ,surf .get_rect (midleft =(col_xs [i ]+14 ,pane_top +header_h //2 )))
        line_y =pane_top +header_h
        pygame .draw .line (self .screen ,GOLD ,(pane_x +12 ,line_y ),(pane_x +pane_w -12 ,line_y ),2 )

        if offset >0 :
            up =self ._render_cached (self .font_small ,"Su / rotella: più recenti",GOLD )
            self .screen .blit (up ,up .get_rect (midleft =(pane_x +20 ,pane_top -22 )))
        if offset +visible <len (sessioni ):
            down =self ._render_cached (self .font_small ,"Giù / rotella: meno recenti",GOLD )
            self .screen .blit (down ,down .get_rect (midleft =(pane_x +20 ,pane_bottom +18 )))

        if not sessioni :
            self .draw_text_shadow (self .font_medium ,"Nessuna sessione registrata",GRAY ,center =(CANVAS_WIDTH //2 ,(rows_top +pane_bottom )//2 ))
        else :
            for row ,s in enumerate (sessioni [offset :offset +visible ]):
                y =rows_top +row *row_h
                row_rect =pygame .Rect (pane_x +12 ,y ,pane_w -24 ,row_h -6 )
                pygame .draw .rect (self .screen ,(40 ,40 ,50 )if (offset +row )%2 ==0 else (48 ,48 ,60 ),row_rect ,border_radius =6 )
                fields =parse_session_line (s )
                for i ,h in enumerate (SESSION_LOG_HEADERS ):
                    col_w =int (pane_w *SESSION_LOG_COL_RATIOS [i ])-(44 if i ==len (SESSION_LOG_HEADERS )-1 else 24 )
                    val =fields [h ]
                    font ,disp =fit_session_line (val ,col_w ,self ._session_log_font ,SESSION_LOG_FONT_SIZE ,SESSION_LOG_MIN_FONT_SIZE )
                    col =GOLD if h =="C/S"else (180 ,180 ,180 )
                    surf =self ._render_cached (font ,disp ,col )
                    self .screen .blit (surf ,surf .get_rect (midleft =(col_xs [i ]+14 ,y +row_h //2 -3 )))
            if len (sessioni )>visible :
                track_h =pane_bottom -rows_top
                bar_h =max (30 ,track_h *visible //len (sessioni ))
                bar_y =rows_top +(track_h -bar_h )*offset //max (1 ,len (sessioni )-visible )
                pygame .draw .rect (self .screen ,(70 ,70 ,85 ),(pane_x +pane_w -16 ,rows_top ,8 ,track_h ),border_radius =4 )
                pygame .draw .rect (self .screen ,GOLD ,(pane_x +pane_w -16 ,bar_y ,8 ,bar_h ),border_radius =4 )

        back_txt =self ._render_cached (self .font_small ,"Indietro",WHITE )
        back_rect =back_txt .get_rect (center =(CANVAS_WIDTH //2 ,CANVAS_HEIGHT -35 ))
        self .session_log_back_rect =back_rect .inflate (30 ,15 )
        if self .session_log_back_rect .collidepoint (mx ,my ):
            back_txt =self ._render_cached (self .font_small ,"Indietro",GOLD )
        self .screen .blit (back_txt ,back_rect )

    def run (self ):
        while self .running :
            events =pygame .event .get ()
            for event in events :
                if event .type ==pygame .QUIT :
                    self .running =False 
                else :
                    self .handle_input (event )
            if events or self .state in ANIMATED_STATES or self .music_crossfade_target is not None or getattr (self ,'_opts_hold',None )is not None :
                self .update ()
                self .draw ()
                self .clock .tick (FPS )
            else :
                self ._last_update_ms =pygame .time .get_ticks ()
                pygame .time .delay (5 )

        pygame .quit ()
        sys .exit ()

if __name__ =="__main__":
    install_exception_logging ()
    log_critical (f"Avvio Math Wizard | platform={sys .platform } | frozen={getattr (sys ,'frozen',False )} | log={LOG_FILES }")
    try :
        g =Game ()
        log_critical (f"Math Wizard v{g .version } pronto")
        g .run ()
    except (SystemExit ,KeyboardInterrupt ):
        raise
    except BaseException :
        log_critical ("Errore fatale:\n"+"".join (traceback .format_exc ()))
        raise
