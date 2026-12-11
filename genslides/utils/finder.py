import re
import genslides.utils.loader as Loader
import genslides.utils.reqhelper as Helper
import genslides.utils.filemanager as FileMan
import genslides.utils.parser as Parser
import genslides.utils.savedata as SaveData
import json
import genslides.task_tools.records as rd
import genslides.task_tools.array as toolarr
import genslides.task_tools.py_parser as pyparse
import genslides.task_tools.text as Txt
import textwrap

def convertTextPartToMsg(md_text, even = True):
    code_pattern = r'```\n(.*?)\n```'
    parts = re.split(code_pattern, md_text, flags=re.DOTALL)
    text = ""
    for i, part in enumerate(parts):
        if i % 2 == 0:  # Non-code parts treated as comments
            if not even:
                text += part.strip()
        else:  # Code parts
            if even:
                text += part.strip()
    if text == "":
        return removeCodeFromMd(md_text,"markdown", even)
    return text

def removeCodeFromMd( md_text : str, keyword: str = 'python' , even = True):
    code_pattern = rf"```{keyword}\n(.*?)\n```"
    parts = re.split(code_pattern, md_text, flags=re.DOTALL)
    text = ""
    for i, part in enumerate(parts):
        if i % 2 == 0:  # Non-code parts treated as comments
            if not even:
                text += part.strip() + "\n"
        else:  # Code parts 
            if even:
                text += part.strip()
    if text == "":
        return md_text
    return text

def convertMdToScript(md_text):
    # print('convert md to script')
    code_pattern = r'```python\n(.*?)\n```'
    
    parts = re.split(code_pattern, md_text, flags=re.DOTALL)
    text = ""
    for i, part in enumerate(parts):
        if i % 2 == 0:  # Non-code parts treated as comments
            pass
            # lines = part.strip().split('\n')
            # comment_lines = ['# ' + line for line in lines]
            # text += '\n'.join(comment_lines) + '\n'
        else:  # Code parts
            text += part.strip() + "\n"
    return text


def getMsgTag()-> str:
    return "msg_content"

def getTknTag()-> str:
    return 'tokens_cnt'

def getMngTag()-> str:
    return 'manager'

def getBranchCodeTag(name: str) -> str:
    return '[[' + name + ':' + 'branch_code' + ']]'

def getFromTask(arr : list, res : str, rep_text, task, manager, index = 0):
        # print('Get from task', task.getName())
        if len(arr) > 5 and 'type' == arr[1]:
                bres, pparam = task.getParamStruct(arr[2])
                if bres and arr[3] in pparam and pparam[arr[3]] == arr[4] and arr[5] in pparam:
                    jtrg_val = pparam[arr[5]]
                    rep_text = rep_text.replace(res, str(jtrg_val))
        elif arr[1] == 'allmsgs':
            tmparg = arr.copy()
            excluded_task_names = []
            while( len(tmparg) > 3 and 'excl' == tmparg[2] ):
                excluded_task_names.append(tmparg[3])
                tmparg.pop(0)
                tmparg.pop(0)
            if len(tmparg) > 3 and tmparg[2] in ['json_msgs','json_msgs_auto_exe']:
                getmsgsparam = {"add_priority":True,"add_task_name":"short"}
                if len(tmparg) > 4:
                    getmsgsparam["prefixsuffix"] = tmparg[3]
                if tmparg[2] == 'json_msgs_auto_exe':
                    getmsgsparam["add_auto_param"] = True
                msgs = task.getMsgs(inparam=getmsgsparam)
            elif ( len(tmparg) > 3 and 'prefix' == tmparg[2] ):
                msgs = task.getMsgs(inparam={"exclude": excluded_task_names, "prefix":tmparg[3]})
                tmparg.pop(0)
                tmparg.pop(0)
            else:
                msgs = task.getMsgs(inparam={"exclude": excluded_task_names})
            out_text = ""
            if len(tmparg) > 3 and 'count' == tmparg[2] and tmparg[3].isalnum():
                count = int(tmparg[3])
                while( len(msgs) > count):
                    msgs.pop(0)
                tmparg.pop(0)
                tmparg.pop(0)
            if len(tmparg) > 2 and 'json_update' == tmparg[2]:
                json_out = {}
                for msg in msgs:
                    jres, jobj = Loader.Loader.loadJsonFromText( msg['content'])
                    if jres and isinstance(jobj, dict):
                        json_out.update(jobj)
                out_text = Loader.Loader.convJsonToText(json_out)
            elif len(tmparg) > 2 and tmparg[2] in ['json_msgs','json_msgs_auto_exe']:
                out_text = Loader.Loader.convJsonToText(msgs)
            elif len(tmparg) > 2 and 'json_list' == tmparg[2]:
                json_out = []
                for msg in msgs:
                    jres, jobj = Loader.Loader.loadJsonFromText( msg['content'])
                    if jres and isinstance(jobj, dict):
                        json_out.append(jobj)
                out_text = Loader.Loader.convJsonToText(json_out)
            elif len(tmparg) > 2 and 'json' == tmparg[2]:
                tmparg.pop(0)
                tmparg.pop(0)
                tmparg.pop(0)
                md_code, tmparg = Txt.getMDcode(tmparg)
                for msg in msgs:
                    jres, jobj = Loader.Loader.loadJsonFromText( msg['content'])
                    if jres:
                        trgjson = Parser.parseJsonKeys(tmparg, jobj)
                        out_text += Txt.convertJsonDictToText(md_code, trgjson)

            elif len(tmparg) > 2 and 'smpl_format' == tmparg[2]:
                for idx, msg in enumerate(msgs):
                    out_text += f"Message #{idx}\n"
                    out_text += 'ROLE: ' + msg['role'] + '\n---\n'
                    out_text += msg['content'] + '\n---\n'
            elif len(tmparg) > 2 and 'dumps' == tmparg[2]:
                for msg in msgs:
                    out_text += msg['content'] + '\n\n'
                out_text = Loader.Loader.convJsonToText(out_text)
            else:
                for msg in msgs:
                    out_text += msg['content'] + '\n\n'
            rep_text = rep_text.replace(res, out_text)
        elif arr[1] == 'name':
            rep_text = rep_text.replace(res, task.getName())
        elif arr[1] == 'short_name':
            rep_text = rep_text.replace(res, task.getShortName())
        elif arr[1] == 'chainnum':
            numbr = len(manager.getBackwardRelatedTaskChainList( task, 1000))
            rep_text = rep_text.replace(res, numbr)
        elif arr[1] == getMsgTag():
            if task.checkType("SetOptions"):
                param = "\nEmpty\n"
            else:
                param = task.getLastMsgContent()
            if len(arr) == 3 and arr[2] == 'json_dump':
                jdump = Loader.Loader.convJsonToText(param)
                if len(jdump) > 3:
                    jdump = jdump[1:-1]
                rep_text = rep_text.replace(res, jdump)

            elif len(arr) == 3 and arr[2] == 'filename':
                rep_text = rep_text.replace(res, FileMan.getFileName( param ))
            elif len(arr) == 3 and arr[2] == 'json':
                bres, jjson = Loader.Loader.loadJsonFromText(param)
                if bres:
                    rep_text = rep_text.replace(res, Loader.Loader.convJsonToText(jjson))
            elif len(arr) > 3 and arr[2] == 'short':
                try:
                    row_length = int(arr[3])
                    symbols_to_show = int(arr[4])
                    text = param if len(param) < symbols_to_show else param[0:symbols_to_show] + "..."
                    if row_length < symbols_to_show:
                        rows = textwrap.wrap(text, row_length)

                    text = "\n".join(rows)

                    rep_text = rep_text.replace(res, text )
                except:
                    pass
            elif len(arr) > 3 and arr[2] == '---':
                text = str(param)
                if arr[3].isdigit():
                    i_vert = int(arr[3])
                    verticaldiv = text.split('[[---]]')
                    if i_vert < len(verticaldiv):
                        text =  verticaldiv[i_vert]
                rep_text = rep_text.replace(res, text)

            elif len(arr) > 3 and arr[2] == 'json_chck':
                text = res
                tmparg = arr.copy()
                tmparg.pop(0) # - link
                tmparg.pop(0) # - msg
                tmparg.pop(0) # - json_chck
                # print('Json check:', tmparg)
                filter_str = Loader.Loader.filter_dicts(param, tmparg)
                if filter_str != "":
                    text  = filter_str
                rep_text = rep_text.replace(res, text)
            elif len(arr) > 3 and arr[2] == 'json2':
                text = res
                bres, jjson = Loader.Loader.loadJsonFromText(param, report=False)
                if bres:
                    # print('arr',arr)
                    tmparg = arr.copy()
                    tmparg.pop(0) # - link
                    tmparg.pop(0) # - msg
                    tmparg.pop(0) # - json2
                    conv = tmparg.pop(0)
                    md_code, tmparg = Txt.getMDcode(tmparg)
                    for i, arg in enumerate(tmparg):
                        if arg == 'index':
                            tmparg[i] = str(index)
                    # print('tmp arg',tmparg)
                    trgjson = Parser.parseJsonKeys(tmparg, jjson)

                    if conv == 'dict_v':
                        if isinstance(trgjson, dict):
                            text = '[[,]]'.join([Loader.Loader.convJsonToText(v) for k,v in trgjson.items()])
                        elif isinstance(trgjson, list):
                            text_arr = []
                            for dd in trgjson:
                                if isinstance(dd, dict):
                                    text_arr.extend([Loader.Loader.convJsonToText(v) for k,v in dd.items()])
                            text = '[[,]]'.join(text_arr)
                    elif conv == 'list' and isinstance(trgjson, list):
                        text = '[[,]]'.join([Loader.Loader.convJsonToText(v) for v in trgjson])
                    elif conv == 'str':
                        if isinstance(trgjson, str):
                            text = trgjson
                        else:
                            text = str(trgjson)
                    elif conv == 'dumps':
                        text = Loader.Loader.convJsonToText(trgjson)[1:-1]
                    elif conv == 'md':
                        text = Txt.convertJsonDictToText(md_code, trgjson)
                    else:
                        text = Loader.Loader.convJsonToText(trgjson)
                rep_text = rep_text.replace(res, text)
            elif len(arr) > 3 and arr[2] == 'json':
                bres, jjson = Loader.Loader.loadJsonFromText(param)
                try:
                    # print('try find json', j)
                    arr_replaced = arr[3].replace("__"," ")
                    jtrg_val = jjson[arr_replaced]
                    if len(arr) > 4 and isinstance(jtrg_val, list) and arr[4].isdigit() and int(arr[4]) < len(jtrg_val):
                        trg_idx = int(arr[4])
                        if len(arr) > 5 and arr[5] in jtrg_val[trg_idx]:
                            rep_text = rep_text.replace(res, str(jtrg_val[trg_idx][arr[5]]))
                        else:
                            rep_text = rep_text.replace(res, str(jtrg_val[trg_idx]))
                    else:
                        if isinstance(jtrg_val, str):
                            rep_text = rep_text.replace(res, jtrg_val)
                        else:
                            rep_text = rep_text.replace(res, json.dumps(jtrg_val))

                except Exception as e:
                    # print("Error:", e,"\nFind json in", task.getName(),':\nTrg json:',param, '\nRes json:',jjson)
                    pass
            elif len(arr) > 3 and arr[2] == 'json_list':
                bres, jjson = Loader.Loader.loadJsonFromText(param, report = False)
                try:
                    if arr[3] == "_":
                        jtrg_val = jjson
                    else:
                        jtrg_val = jjson[arr[3]]
                    # print("json:", jtrg_val)
                    # print("arg:", len(arr))
                    # print("arg:", arr)
                    # print("Index", index)

                    if isinstance(jtrg_val, list):
                        text  = ''
                        index_max = len(jtrg_val)
                        if len(arr) > 4 and arr[4] == "index" and int(arr[5]) < index_max:
                            val_index = jtrg_val[int(arr[5]) - 1]
                            if len(arr) > 5 and arr[5] == "str" and isinstance(val_index, list):
                                text = '[[,]]'.join([Loader.Loader.convJsonToText(v) for v in val_index])
                            elif len(arr) > 5 and arr[5] == "str" and isinstance(val_index, dict):
                                text = '[[,]]'.join([Loader.Loader.convJsonToText(v) for k,v in val_index.items()])

                            else:
                                text = Loader.Loader.convJsonToText(val_index)
                        else:
                            for p in range(len(jtrg_val)):
                                if isinstance(jtrg_val[p], dict):
                                    if len(arr) > 4 and arr[4] in jtrg_val[p]:
                                        text_p = jtrg_val[p][arr[4]]
                                    else:
                                        text_p = Loader.Loader.convJsonToText(jtrg_val[p])
                                else:
                                    text_p = jtrg_val[p]
                                text += str(p+1) + '. ' + str(text_p) + '\n'
                        rep_text = rep_text.replace(res, text)
                    else:
                        rep_text = rep_text.replace(res, Loader.Loader.convJsonToText(jtrg_val))
                except Exception as e:
                    print("Erorr find json list in", task.getName(),':',e)
            elif len(arr) > 3 and arr[2] == 'filenamesbypath':
                names = FileMan.getFilesInFolder(param)
                rep_text = rep_text.replace(res, ';'.join(names))
            elif len(arr) > 3 and arr[2] == 'filepathsbypath':
                names = FileMan.getFilenamesFromFilepaths(param)
                rep_text = rep_text.replace(res, ';'.join(names))
            else:
                # print("Replace", res, "from",task.getName())
                rep_text = rep_text.replace(res, str(param))
        elif arr[1] == getTknTag():
            tkns, price = task.getCountPrice()
            rep_text = rep_text.replace(res, str(tkns))
        elif arr[1] == 'branch_code':
            p_tasks = task.getAllParents()
            # print('Get branch code',[t.getName() for t in p_tasks])
            code_s = ""
            if len(p_tasks) > 0:
                trg = p_tasks[0]
                code_s = manager.getShortName(trg.getType(), trg.getName())
                for i in range(len(p_tasks)-1):
                    code_s += p_tasks[i].getBranchCode( p_tasks[i+1])
            rep_text = rep_text.replace(res, code_s)
        elif arr[1] == 'code2':
            script_text = convertMdToScript(md_text=task.getLastMsgContent2())
            if len(arr) > 2:
                array_data = pyparse.getCodeParsingByArgs(arr, script_text)

                if len(array_data) == 0:
                    pass
                elif arr[-1] == 'lines':
                    script_text = '\n'.join(array_data)
                elif arr[-1] == 'text':
                    script_text = ', '.join(array_data)
                elif arr[-1] == 'json':
                    script_text = Loader.Loader.convJsonToText([{'idx':i,'content':t, 'chck':False} for i,t in enumerate(array_data)])
                else:
                    script_text = ""
            if isinstance(script_text, str):
                rep_text = rep_text.replace(res, script_text)
        elif arr[1] == 'code':
            script_text = convertMdToScript(md_text=task.getLastMsgContent2())
            if len(arr) > 2:
                script_text = pyparse.parse_text(script_text, arr[2])
            rep_text = rep_text.replace(res, script_text)
        elif arr[1] == 'remove_code':
            script_text = removeCodeFromMd( md_text= task.getLastMsgContent())
            rep_text = rep_text.replace(res, script_text)
        elif arr[1] == 'get_md_part' and len(arr) > 2:
            even = True if len(arr) > 3 and arr[3] == 'even' else False
            script_text = removeCodeFromMd(md_text=task.getLastMsgContent(),keyword=arr[2], even=even)
            rep_text = rep_text.replace(res, script_text)
        elif arr[1] == 'text_ins_even':
            script_text = convertTextPartToMsg(md_text=task.getLastMsgContent())
            if len(arr) > 2 and arr[2] == 'json_dumps':
                    script_text = Loader.Loader.convJsonToText( script_text )
            rep_text = rep_text.replace(res, script_text)
        elif arr[1] == 'text_ins':
            script_text = convertTextPartToMsg(md_text=task.getLastMsgContent(), even=False)
            if len(arr) > 2:
                if arr[2] == 'json_dumps':
                    script_text = Loader.Loader.convJsonToText( script_text )
            rep_text = rep_text.replace(res, script_text)
        elif arr[1] == 'param' and len(arr) > 3:
            pres, pparam = task.getParamStruct(arr[2])
            if pres:
                if arr[2] == 'records':
                    records = rd.getTrgInfoInRecordsByOptions(pparam, arr)
                    if records != "":
                        rep_text = rep_text.replace(res, records)
                    else:
                        rep_text = rep_text.replace(res, f"Record error")
                elif arr[2] == 'array' and len(arr) > 4 and arr[3] == "array":
                    try:
                        value = int(arr[4])
                        text = toolarr.getArrayByIndex(pparam["array"], value, pparam, task)
                        rep_text = rep_text.replace(res, text)
                    except:
                        rep_text = rep_text.replace(res, f"Array error")
                elif arr[3] in pparam:
                    value = pparam[arr[3]]
                    if isinstance(value, str):
                        rep_text = rep_text.replace(res, pparam[arr[3]])
                    else:
                        rep_text = rep_text.replace(res, str(pparam[arr[3]]))
                else:
                    target = arr[2] + "("
                    if isinstance(pparam, dict):
                        keys = [k for k, v in pparam.items()]
                        target += ",".join(keys) + ")"
                    else:
                        target += "not_dict)"
                    rep_text = rep_text.replace(res, f"[[FINDER_ERROR: in `{target}` there is no `{arr[3]}`]]")
            else:
                rep_text = rep_text.replace(res, f"[[FINDER_ERROR:No target param: `{arr[2]}`]]")
        return rep_text

def shiftParentTags( text : str, shift : int ):
    results = re.findall(r"\[\[.*?\]\]", text)
    for res in results:
        tags_arr = res[2:-2].split(":")
        for tag in tags_arr:
            index = 0
            found = False
            if tag.startswith('parent') and len(tag) > 6:
                parent_tag = tag.split('_')
                if len(parent_tag) == 2 and parent_tag[1].isdigit():
                    index = int(parent_tag[1])
                    index += shift
                    found = True
            elif tag == 'parent':
                index = 1 + shift
                found = True
            if found:
                if index > 1:
                    change_parent = '_'.join([ parent_tag[0], str(index)])
                elif index == 1:
                    change_parent = parent_tag[0]
                if index > 0:
                    target_parent = tag
                    text = text.replace(target_parent, change_parent)
    return text



def findByKey(text, manager , base, reqhelper : Helper.RequestHelper):
         results = re.findall(r"\[\[.*?\]\]", text)
         n_res = []
         for res in results:
             arr = res[2:-2].split(":")
             tmp_ress = []
             try:
                for res1 in arr:
                    if res1.startswith('parent') and len(res1) > 6:
                        vals = res1.split('_')
                        if len(vals) == 2 and vals[1].isdigit():
                            for idx in range(int(vals[1])):
                                tmp_ress.append('parent')
                        else:
                            tmp_ress.append(res1)
                    else:
                        tmp_ress.append(res1)
             except Exception as e:
                print('error check array:', e)
             n_arr = '[[' + ':'.join(tmp_ress) + ']]' 
             text = text.replace(res, n_arr)
             if res != n_arr:
                n_res.append(n_arr)
             else:
                n_res.append(res)

         results = n_res




         rep_text = text
         for res in results:
             arr = res[2:-2].split(":")

                         #  print("Keys:", arr)
             if len(arr) > 1:
                 task = None
                 if arr[0] == 'manager':
                    if len(arr) > 2 and arr[1] == 'path':
                        if arr[2] == 'fld':
                            trg_text = Loader.Loader.getFolderPath(path=manager.getPath())
                        elif arr[2] == 'spc':
                            trg_text = Loader.Loader.getFolderPath(path=manager.getPath(), to_par_fld = False)
                        else:
                            trg_text = res
                        if len(arr) > 3 and arr[3] == 'name':
                            trg_text = FileMan.getFileName(trg_text)
                        rep_text = rep_text.replace(res, trg_text)
                    elif arr[1] == 'path':
                        trg_text = manager.getPath()
                        trg_text = Loader.Loader.getUniPath(trg_text)
                        rep_text = rep_text.replace(res, str(trg_text))
                    elif arr[1] == 'current':
                        task = manager.getCurrentTask()
                        arr.pop(0)
                 elif arr[0] == 'parent':
                    task = base.getParent()
                 elif arr[0] == 'project':
                    if len(arr) > 2:
                        rres, rvalue = reqhelper.getValue(arr[1], arr[2])
                        if rres:
                            rep_text = rep_text.replace(res, str(rvalue))
                 elif arr[0] == 'global':
                    if len(arr) > 1:
                        if arr[1] == 'path':
                            rep_text = rep_text.replace(res, Loader.Loader.getProgramFolder())
                 else:
                    task = base.getAncestorByName(arr[0])
                 if task:
                     while( arr[1] == 'parent'):
                         task = task.getParentForFinder()
                         if task is None:
                             return text
                         arr.pop(0)
                     rep_text = getFromTask(arr, res, rep_text, task, manager)
                 else:
                    #  print("No task", arr[0])
                     pass
             else:
                # print("Incorrect len")
                pass
         return rep_text

def getKey(task_name, fk_type, param_name, key_name, manager) -> str:
    if fk_type == 'msg':
        value = task_name + ':msg_content'
    elif fk_type.startswith('json'):
        value = task_name + ':msg_content:'+ fk_type + ':'
    elif fk_type == 'tokens':
        value = task_name + ':' + getTknTag()
    elif fk_type == 'br_code':
        value = task_name + ':' + getBranchCodeTag()
    elif fk_type == 'param':
        value = task_name + ':' + param_name + ':' + key_name 
    elif fk_type == 'code':
        value = task_name + ':code'
    elif fk_type == 'man_path':
        value = "manager:path"
    elif fk_type == 'man_curr':
        value = "manager:current"
    value = '[[' + value + ']]'
    return value

def getKayArray():
    return ['msg','json','json_list','param','tokens','man_path','man_curr','br_code','code']

def getExtTaskSpecialKeys():
    return ['input', 'output', 'stopped', 'check']


def extract_values(text):
    """
    Extracts all innermost values enclosed in double brackets [[...]] from a string,
    handling multiple occurrences, nested brackets, and ignoring brackets with spaces.
    """
    results = []
    matches = re.finditer(r"\[\[.*?\]\]", text)

    for match in matches:
        start, end = match.span()
        inner_text = text[start:end]

        if " " in inner_text[2:-2]:
            continue

        nested_start = inner_text.find("[[", 2)

        if nested_start != -1:
            innermost_start = inner_text.rfind("[[")
            innermost_end = inner_text.find("]]", innermost_start + 2)
            innermost_text = inner_text[innermost_start + 2:innermost_end]
            if " " in innermost_text:
                continue
            results.append('[['+ innermost_text + ']]')
        else:
            results.append('[[' + inner_text[2:-2] + ']]')

    return results

def findByKey2(text, manager , base):
        reqhelper = manager.helper
        # pattern = r"\[\[((?:(?!\[\[|\]\]).)*?)\]\]"
        # pattern = r"\[\[.*?\]\]"
        # results = re.findall(pattern, text)
        results = extract_values(text)
        n_res = []
        repeat = False
        for res in results:
            arr = res[2:-2].split(":")
            tmp_ress = []
            try:
                for res1 in arr:
                    if res1.startswith('parent') and len(res1) > 6:
                        vals = res1.split('_')
                        if len(vals) == 2 and vals[1].isdigit():
                            for idx in range(int(vals[1])):
                                tmp_ress.append('parent')
                        else:
                            tmp_ress.append(res1)
                    else:
                        tmp_ress.append(res1)
            except Exception as e:
                print('error check array:', e)
            n_arr = '[[' + ':'.join(tmp_ress) + ']]' 
            text = text.replace(res, n_arr)
            if res != n_arr:
                n_res.append(n_arr)
            else:
                n_res.append(res)
        results = n_res
        rep_text = text
        out_results_cnt = len(results)
        out_target_task = base
        for res in results:
            arr = res[2:-2].split(":")
            if len(arr) > 1:
                task = None
                if arr[0] == 'manager':
                    if len(arr) > 2 and arr[1] == 'path':
                        if arr[2] == 'fld':
                            trg_text = Loader.Loader.getFolderPath(path=manager.getPath())
                        elif arr[2] == 'spc':
                            trg_text = Loader.Loader.getFolderPath(path=manager.getPath(), to_par_fld = False)
                        else:
                            trg_text = Loader.Loader.restorePathUsingManPath(arr[2],manager.getPath())
                        if len(arr) > 3 and arr[3] == 'name':
                            trg_text = FileMan.getFileName(trg_text)
                        rep_text = rep_text.replace(res, trg_text)
                    elif len(arr) > 1 and arr[1] == 'id':
                        trg_text = manager.getUpdateSessionId()
                        rep_text = rep_text.replace(res, trg_text)
                    elif len(arr) > 2 and arr[1] == 'global':
                        gres, trg_text = manager.getGlobalValue(arr[2])
                        if gres and isinstance(trg_text, str):
                            rep_text = rep_text.replace(res, trg_text)
                    elif len(arr) > 2 and arr[1] == 'time_name':
                        trg_text = SaveData.getTimeForProjectName()
                        rep_text = rep_text.replace(res, trg_text)
                    elif len(arr) > 2 and arr[1] == 'time':
                        trg_text = SaveData.getTimeForSaving()
                        rep_text = rep_text.replace(res, trg_text)
                    elif arr[1] == 'path':
                        trg_text = manager.getPath()
                        trg_text = Loader.Loader.getUniPath(trg_text)
                        rep_text = rep_text.replace(res, str(trg_text))
                    elif arr[1] == 'current':
                        task = manager.getCurrentTask()
                        arr.pop(0)
                    else:
                        task = manager.getTaskByAnyName(arr[1])
                        arr.pop(0)
                elif arr[0] == 'parent':
                    task = base.getParent()
                    if len(arr) > 2 and arr[1] == 'tag':
                        tags_list =arr[2].split(',')
                        task = base.getParentByTags( tags_list)
                        arr.remove(arr[1])
                        arr.remove(arr[1])
                elif arr[0] == 'child':
                    if len(arr) > 2 and arr[1] == 'tag':
                        tags_list =arr[2].split(',')
                        task = base.getChildByTags( tags_list)
                        arr[0] = 'parent'
                        arr.remove(arr[1])
                        arr.remove(arr[1])
                elif arr[0] == 'project':
                    if len(arr) > 2:
                        rres, rvalue = reqhelper.getValue(arr[1], arr[2])
                        if rres:
                            rep_text = rep_text.replace(res, str(rvalue))
                elif arr[0] == 'global':
                    if len(arr) > 1:
                        if arr[1] == 'path':
                            rep_text = rep_text.replace(res, Loader.Loader.getProgramFolder())
                elif arr[0] == 'current':
                    rep_text = getFromTask(arr, res, rep_text, base, manager)
                    base.freeTaskByParentCode()
                else:
                    pass
                if task:
                    index = 0
                    while( arr[1] == 'parent'):
                        task = task.getParentForFinder()
                        if task is None:
                             return text, out_target_task, out_results_cnt, repeat
                        arr.pop(0)
                        index +=1
                    if arr[1] == 'rpt':
                        arr.remove('rpt')
                        repeat = True
                    else:
                        out_target_task = task
                    rep_text = getFromTask(arr, res, rep_text, task, manager, index)
                    task.freeTaskByParentCode()
                else:
                    #  print("No task", arr[0])
                    index, task = base.getIdxAncestorTaskByName(arr[0])
                    if task:
                        rep_text = getFromTask(arr, res, rep_text, task, manager, index)
                        task.freeTaskByParentCode()
                        out_target_task = task

            elif len(arr) == 1:
                if arr[0] == 'name':
                    rep_text = rep_text.replace(res, base.getName())
            else:
                # print("Incorrect len")
                pass
        return rep_text, out_target_task, out_results_cnt, repeat

