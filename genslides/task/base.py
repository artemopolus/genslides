import genslides.utils.reqhelper as ReqHelper
import genslides.utils.request as Requester
import genslides.utils.loader as Loader
import genslides.utils.filemanager as Fm
# import genslides.commands.create as create
from genslides.helpers.singleton import Singleton

import os
from os import listdir
from os.path import isfile, join

import json
import copy
import logging

logger = logging.getLogger(__name__)



class TaskManager(metaclass=Singleton):
    def __init__(self) -> None:
        self.task_id = 0
        self.task_list = []
        self.model_list = []

        self.tasks_cache = []
        self.setDefaultProj()

    def getListBasedOptionsDict(self, param):
        with open(os.path.join('config','options.json')) as f:
            opt_params = json.load(f)
        if 'type' in param:
            for p in opt_params:
                if p['type'] == param['type']:
                    return [k for k,v in p.items() if k != 'type']
        return []

    def getParamOptBasedOptionsDict(self):
        with open(os.path.join('config','options.json')) as f:
            opt_params = json.load(f)
        return [p['type'] for p in opt_params]
 

    def getParamBasedOptionsDict(self, param_name):
        with open(os.path.join('config','options.json')) as f:
            opt_params = json.load(f)
        for p in opt_params:
            if p['type'] == param_name:
                for k, v in p.items():
                    if k == 'path_to_trgs' and param_name == 'script':
                        p[k] = v
                    elif isinstance(v,list):
                        if len(v) > 0:
                            p[k] = v[0]
                        else:
                            p[k] = v
                return p
        return None
     
    def getOptionsBasedOptionsDict(self, param_name, param_key):
        with open('config\\options.json') as f:
            opt_params = json.load(f)
        for p in opt_params:
            if p['type'] == param_name and param_key in p:
                if isinstance(p[param_key], list):
                    initial_parameters = p[param_key]
                    initial_parameters.extend(
                        [
                            "[[current:msg_content]]",
                            "[[parent:msg_content]]",
                            "[[parent_2:msg_content]]",
                            "[[parent:msg_content:json:key]]"
                        ])
                    return initial_parameters
                else:
                    return [p[param_key]]
        return []

        

    def getId(self, task, manager = None) -> int:
        id = self.task_id
        name = task.getType() + str(id)
        # Учитывать информацию от менеджера, управляющего задачей: использовать его конкретный путь, а не стандартный
        if manager is not None:
            mypath = manager.getPath()
        else:
            mypath = 'saved'
        onlyfiles = [f.split('.')[0] for f in listdir(mypath) if isfile(join(mypath, f))]
        while name in onlyfiles:
            id += 1
            name = task.getType() + str(id)
        self.task_id = id + 1
        if task not in self.task_list:
            self.task_list.append(task)
        return id
    
    def setDefaultProj(self):
        self.cur_task_path = 'saved/'
        self.cur_proj_name = ''
        self.proj_pref = ''
    
    def setPath(self, path: str):
        self.cur_task_path = path

    def setProjPrefix(self, proj_name):
        self.cur_proj_name = proj_name
        self.proj_pref = proj_name + '_'

    def getProjPrefix(self) -> str:
        return self.proj_pref
    

    def getTaskExtention(self) -> str:
        return '.json'
    
    def getPath(self) -> str:
        if not os.path.exists(self.cur_task_path):
            os.makedirs(self.cur_task_path)
        return self.cur_task_path
    
    def getLinks(self, mypath, trg_files = []):
        # mypath = self.getPath()
        # print('Get links by path', mypath)
        if len(trg_files):
            onlyfiles = trg_files
        else:
            onlyfiles = [f for f in listdir(mypath) if isfile(join(mypath, f))]
        out = []
        for filename in onlyfiles:
            path = join(mypath,filename)
            try:
                with open(path, 'r') as f:
                    rq = json.load(f)
                if 'linked' in rq:

                    pair = {}
                    pair['name'] = filename.split('.')[0]
                    pair['linked'] = rq['linked']
                    out.append(pair)
            except Exception as e:
                pass
        return out
    
    def loadTasksCache(self, mypath):
        logger.debug("loadTasksCache")
        trgfldpath = Loader.Loader.getUniPath(mypath)
        for cache in self.tasks_cache:
            cache_path = cache['path']
            if cache_path == trgfldpath:
                logger.debug("Cache %s == %s return", cache_path, trgfldpath)
                return
        new_cache = {'path':trgfldpath}
        onlyfiles = Fm.getFilesInFolder(trgfldpath)
        taskspack = []
        for filename in onlyfiles:
            path = join(mypath,filename)
            logger.debug('Check path=%s',path)
            try:
                with open(path, 'r') as f:
                    rq = json.load(f)
                if 'parent' in rq:
                    path_from_file = rq['parent']
                    parent_path = ""
                    # print(path_from_file.split('/'))
                    if len(path_from_file.split('/')) > 1:
                        print('Load from old style')
                        parent_path = path_from_file
                    else:
                        if path_from_file != "":
                            parent_path = os.path.join(mypath , path_from_file + self.getTaskExtention())
                    if 'chat' in rq and 'type' in rq:
                        taskspack.append({'task_path': path, 'parent_path':parent_path, 'filename':filename})
            except Exception as e:
                # print("Task prompts error=", type(e),"using", path)
                pass
        new_cache['tasks'] = taskspack
        self.tasks_cache.append(new_cache)

    def clearTasksCache(self):
        self.tasks_cache.clear()

    def getTaskPromptsFromCache(self,mypath, trg_path = "", ignore_safe = False, trg_tasks = []):
        self.loadTasksCache( mypath )
        trgfldpath = Loader.Loader.getUniPath(mypath)
        out = []
        if trg_path != "":
            trg_path = Loader.Loader.getUniPath(trg_path)
        for cache in self.tasks_cache:
            if cache['path'] == trgfldpath:
                for task_info in cache['tasks']:
                    if task_info['parent_path'] == trg_path:
                        try:
                            with open(task_info['task_path'], 'r') as f:
                                rq = json.load(f)
                            filename = task_info['filename']
                            logger.debug("Load %s", filename)
                            if len(rq['chat']) == 0:
                                elem = {'role': 'user','content': ''}
                            else:
                                if rq['type'] == "RichText":
                                    elem = rq['chat'].pop()
                                elem = rq['chat'].pop()
                            pair = {}
                            # pair['type'] = rq['type']
                            pair['type'] =filename.split('.')[0] 
                            pair['content'] = elem['content']
                            pair['role'] = elem['role']

                            filenamearr = filename.split('.')
                            if len(filenamearr) == 2:
                                pair['trgtaskname'] = filenamearr[0]

                            out.append(pair)
                        except Exception as e:
                            print(f"Error load from cache: {e}")
        return out
 


    def getTaskPrompts(self,mypath, trg_path = "", ignore_safe = False, trg_tasks = []):
        mypath = Loader.Loader.getUniPath(mypath)
        # print('Get task prompts in folder', mypath, 'with path', trg_path, 'ignore_safe=', ignore_safe)
        pr_ch = []
        if trg_path != "":
            trg_path = Loader.Loader.getUniPath(trg_path)
            with open(trg_path, 'r') as f:
                pr_fl = json.load(f)
                if 'params' in pr_fl:
                    for param in pr_fl['params']:
                        if 'type' in param and param['type'] == 'child' and 'name' in param:
                            pr_ch.append(param['name'] + self.getTaskExtention())
            # print('Childs:', pr_ch)
        if len(trg_tasks):
            onlyfiles = trg_tasks
        else:
            onlyfiles = [f for f in listdir(mypath) if isfile(join(mypath, f))]
        for child in pr_ch:
            if child in onlyfiles:
                onlyfiles.insert(0, onlyfiles.pop(onlyfiles.index(child)))
        out = []
        idx = 0
        # print('Get available tasks from',len(onlyfiles),'files')
        for filename in onlyfiles:
            idx += 1
            path = join(mypath,filename)
            # print('Check path=',path)
            try:
                with open(path, 'r') as f:
                    rq = json.load(f)
                if 'parent' in rq:
                    # print(path)
                    path_from_file = rq['parent']
                    parent_path = ""
                    # print(path_from_file.split('/'))
                    if len(path_from_file.split('/')) > 1:
                        print('Load from old style')
                        parent_path = path_from_file
                    else:
                        # path_from_file = path_from_file.split('/')[-1]
                        if path_from_file != "":
                            parent_path = os.path.join(mypath , path_from_file + self.getTaskExtention())
                    # print('Check path:',parent_path,'=',trg_path)
                    if parent_path == trg_path and 'chat' in rq and 'type' in rq:
                        # print("Get propmt from=",path)
                        # if rq['type'].endswith("RichText") or rq['type'].endswith("Response"):
                        if len(rq['chat']) == 0:
                            elem = {'role': 'user','content': ''}
                        else:
                            if rq['type'] == "RichText":
                                elem = rq['chat'].pop()
                            elem = rq['chat'].pop()
                        pair = {}
                        # pair['type'] = rq['type']
                        pair['type'] =filename.split('.')[0] 
                        pair['content'] = elem['content']
                        pair['role'] = elem['role']

                        filenamearr = filename.split('.')
                        if len(filenamearr) == 2:
                            pair['trgtaskname'] = filenamearr[0]

                        out.append(pair)
                        
                        # for elem in rq['chat']:
                        #     if elem['role'] == 'user':
                        #         pair = {}
                        #         pair['type'] = rq['type']
                        #         pair['content'] = elem['content']
                        #         out.append(pair)
            except json.decoder.JSONDecodeError as e:
                print("Get json error on task prompts=", e,"using", path)
            except Exception as e:
                # print("Task prompts error=", type(e),"using", path)
                pass
            if  ignore_safe and trg_path != "" and len(out) == len(pr_ch):
                break
        # print('Target files count:',len(pr_ch),'from',len(onlyfiles),'for', trg_path,'in', idx, 'iter')
        return out




class TaskDescription():
    def __init__(self, prompt = "", method = None, parent=None, helper=None, 
                 requester=None, target=None, manager=None, id = 0, type = "", 
                 prompt_tag = "user", filename = "", enabled = False, 
                 params = [], manual = False, stepped = False, trgtaskname = "", update_on = True) -> None:
        self.manager = manager
        self.prompt = prompt
        self.prompt_tag = prompt_tag
        self.method = method
        self.parent = parent
        self.helper = helper
        self.requester = requester
        self.target = target
        self.id = id
        self.type = type
        self.filename = filename
        self.enabled = enabled
        self.params = params
        self.manual = manual
        self.stepped = stepped
        self.trgtaskname = trgtaskname
        self.update_on = update_on

class BaseTask():
    def __init__(self, task_info : TaskDescription, type = 'None') -> None:
        self.manager = task_info.manager
        self.childs = []
        self.is_solved = False
        self.reqhelper = task_info.helper
        self.requester = task_info.requester
        self.crtasklist = []

        type = task_info.type
        self.type = type
        self.init = self.reqhelper.getInit(type)
        self.endi = self.reqhelper.getEndi(type)

        self.prompt = task_info.prompt
        self.prompt_tag = task_info.prompt_tag
        
        self.method = task_info.method
        task_manager = TaskManager()
        self.id = task_manager.getId(self, self.manager)
        self.pref = self.manager.getProjPrefix()
        self.parent = None
        self.affect_to_ext_list = []
        self.by_ext_affected_list = []
        self.queue = []
        self.is_freeze = False
        self.trgtaskname = task_info.trgtaskname
        self.name =  ""
        if self.trgtaskname != "":
            if self.manager.getTaskByName(self.trgtaskname) == None:
                self.setName(self.trgtaskname)
        else:
            self.setName( self.type + str(self.id))
        request = str(self.init) + str(self.prompt) + str(self.endi)
        self.task_description = "Task type = " + self.type + "\nRequest:\n" + request
        self.task_creation_result = "Results of task creation:\n"

        self.setParent(task_info.parent)
            # if self.parent.is_freeze:
                # self.is_freeze = True
        
        self.target = task_info.target
        self.filename = task_info.filename

        self.block_on = False
    
    def registerOnMsgDiffCallback ( self, callback):
        pass
    def unRegisterOnMsgDiffCallback ( self, callback):
        pass


    def getShortName( self ) -> str:
        return self.manager.getShortName(self.getType(), self.getName())

    def getBranchCodeTag(self) -> str:
        p_tasks = self.getAllParents()
        # print('Get branch code',[t.getName() for t in p_tasks])
        code_s = ""
        if len(p_tasks) > 0:
            trg = p_tasks[0]
            code_s = self.manager.getShortName(trg.getType(), trg.getName())
            for i in range(len(p_tasks)-1):
                code_s += p_tasks[i].getBranchCode( p_tasks[i+1])
        return code_s


    def getManager(self):
        return self.manager
    
    def setManager(self, manager):
        self.manager = manager

    def getParent(self):
        return self.parent
    
    def freezeTask(self):
        self.is_freeze = True
        # self.update()

    def unfreezeTask(self):
        self.is_freeze = False
        # self.update()

    def getRichPrompt(self) -> str:
        out = self.prompt
        if not isinstance( out, str):
            out = str(out)
        if not out.startswith(self.init):
            out = self.init + out
        if not out.endswith(self.endi):
            out += self.endi
        for task in self.by_ext_affected_list:
            out += " " + task.prompt
        return out
    
    def getJson(self):
        return None
    

    def getIdStr(self) -> str:
        return str(self.id)
    
    
    def setName(self, name : str):
        name = self.pref + name
        if name == self.name:
            return
        old_name = self.name
        self.name = name
        # print("My new name is", self.name,", was", old_name)

        if self.parent:
            self.parent.updateNameQueue(old_name, name)

        for info in self.by_ext_affected_list:
            info.parent.updateNameQueue(old_name, name)

    def getClearName(self, manager) -> str:
        return manager.getParentSavingName(self)
    
    def getNameForDrawing(self) -> str:
        return self.getName()
    
    def getName(self) -> str:
        return self.name
    
    def getType(self) -> str:
        return self.type

    def drawAsRootTaskSymbol(self):
        return self.isRootParent()

    def checkType(self, trg: str) -> bool:
        return self.type.endswith(trg)
    
    def getConvertedType( self, convertions_list : list[dict]):
        for conv in convertions_list:
            if self.checkType(conv.get("src", "")):
                return conv.get("trg", self.getType())
        return self.getType()
    
    def isExternalProjectTask(self):
        return False
    
    def isReceiver(self) ->bool:
        return False

    def isInputTask(self):
        return True
    
    def isRootParent(self):
        return self.parent is None
    
    def getRootParent(self):
        par = self
        index = 0
        while(index < 1000):
            if not par.isRootParent():
                par = par.parent
            else:
                break
            index += 1
        return par

    def getTree(self, max_childs = -1):
        par = self.getRootParent()
        out = par.getAllChildChains(max_childs=max_childs)
        return out
    
    def getClosestBranching(self):
        tasks = self.getAllParents()
        idx = 0
        while(len(tasks)):
            task = tasks.pop(-1)
            if len(task.getChilds()) > 1 or task.isRootParent():
                return task, idx
            idx += 1
        return self, idx
    
    def getDistance( self, target) -> int:
        if target in self.getAllParents():
            for idx, task in enumerate(self.getAllParents(revert_dir=True)):
                if task == target:
                    return idx
        elif self in target.getAllParents():
            for idx, task in enumerate(target.getAllParents(revert_dir=True)):
                if task == self:
                    return idx
        return -1
    
    def getAllParentNames(self, exclude = "", max_index = -1, revert_dir = False) -> list[str]:
        excl_types = exclude.split(",")
        names = [] 
        for t in self.getAllParents(max_index, revert_dir):
            if t.getType() not in excl_types:
                names.append(t.getName())
        return names
    
    def getAllParents(self, max_index = -1, revert_dir = False):
        par = self
        index = 0
        out = [self]
        while(index < 1000):
            if par.parent:
                if par not in par.parent.getChilds(): #ExtProject issue
                    found = False
                    for child in par.parent.getChilds():
                        if child.checkType( 'ExtProject') and child.isTaskInternal(par):
                            p = [par.parent, child]
                            out.pop(0)
                            p.extend(out)
                            out = p
                            found = True
                            break
                    # if not found:
                    #     raise Exception('Parent',par.parent.getName(),'task not connected with target', par.getName())
                else:
                    p = [par.parent]
                    p.extend(out)
                    out = p
                par = par.parent
            else:
                if par.caretaker is not None:
                    out.pop(0)
                    p = [par.caretaker]
                    p.extend(out)
                    out = p
                break
            index += 1
            if max_index != -1 and index > max_index:
                break
        # print('Parent list:', [t.getName() for t in out])
        if revert_dir:
            return list(reversed(out))
        return out

    def getChildChainList(self):
        index = 0
        branch_list = [{'branch':[self],'done':False,'parent':None,'i_par':None,'idx':[]}]
        while(index < 1000):
            childs_to_add = []
            for branch in branch_list:
                trg = branch['branch'][-1]
                j = 0
                while (j < 1000 and not branch['done']):
                    childs = trg.getChilds()
                    if len(childs) == 1:
                        branch['branch'].append(childs[0])
                        trg = childs[0]
                    elif len(childs) > 1:
                        childs_to_add.extend(childs)
                        branch['done'] = True
                        break
                    else:
                        branch['done'] = True
                        break
                    j += 1
            if len(childs_to_add) == 0:
                break
            for child in childs_to_add:
                branch_list.append({'branch':[child],'done':False,'parent':None,'i_par':None,'idx':[]})

            index += 1
        
        for j in range(len(branch_list)):
            trg = branch_list[j]['branch'][-1]
            childs = trg.getChilds()
            i_out = []
            for i in range(len(branch_list)):
                if branch_list[i]['branch'][0] in childs:
                    i_out.append(i)
                    branch_list[i]['parent'] = trg
                    branch_list[i]['i_par'] = j
            print(i_out)
            branch_list[j]['idx'] = i_out
        return branch_list
    
    def getLinkedTaskFromBranches(self, branches):
        linked_task = []
        for branch in branches:
            for link in branch['links']:
                if link['in'].isLinkForCopy():
                # if link['dir'] == 'in':
                    linked_task.extend([link['in']])
        return linked_task
    
    def printOneBranchInfo(self, branch):
             print('|',
                  [task.getName() for task in branch['branch']], 
                  branch['done'],'idx=', branch['idx'],'par=' , 
                  branch['parent'].getName() if branch['parent'] else "None", 'idx_par=',
                  branch['i_par'],
                  'links=',[[t['in'].getName(),t['out'].getName()] for t in branch['links']])
    
    def printBranchesInfo(self, tasks_chains):
        i = 0
        for branch in tasks_chains:
            print(i,'|',
                  [task.getName() for task in branch['branch']], 
                  branch['done'],'idx=', branch['idx'],'par=' , 
                  branch['parent'].getName() if branch['parent'] else "None", 'idx_par=',
                  branch['i_par'],
                  'links=',[[t['in'].getName(),t['out'].getName()] for t in branch['links']])
            i += 1

# TODO: нефига не работает копирование чинить нада
    def getTasksFullLinks(self, pparam):
        # print('Get child and links for target branch',self.getName())
        branches = self.getChildAndLinks(self, pparam)
        if not pparam['link']:
            return branches
        idx = 0
        linked_task = self.getLinkedTaskFromBranches(branches)
        while(idx < 1000):
            tmp = []
            for task in linked_task:
                start_idx = len(branches)
                # print('Get childs and links for linked branch', task.getName())
                new_b = self.getChildAndLinks(task, pparam, start_j=start_idx)
                print('Initial links')
                self.printBranchesInfo(branches)
                print(f"Add branch using links of {task.getName()} task")
                self.printBranchesInfo(new_b)
                if 'av_cp' in pparam and pparam['av_cp']:
                    add_branch = []
                    for branch_info in new_b:
                        found = False
                        found_branch = None
                        lnk_tasks = [task for task in branch_info['branch']]
                        for curbra_info in branches:
                            trg_tasks = [task  for task in curbra_info['branch']]
                            for task in lnk_tasks:
                                if task in trg_tasks:
                                    found = True
                                    found_branch = curbra_info
                                    break 
                            if found:
                                break
                        if not found:
                            add_branch.append(branch_info)
                        else:
                            print('Found double')
                            self.printOneBranchInfo(found_branch)
                            self.printOneBranchInfo(branch_info)
                            if len(found_branch['branch']) < len (branch_info['branch']):
                                for j,branch in enumerate(branches):
                                    if branch == found_branch:
                                        branches[j] = branch_info
                    branches.extend(add_branch)
                    tmp.extend(add_branch)
                else:
                    branches.extend(new_b)
                    tmp.extend(new_b)
            linked_task = self.getLinkedTaskFromBranches(tmp)
            idx += 1
        return branches
    
    # Возвращает можно ли вообще копировать наследников ветки 
    def isLinkForCopy(self):
        return True
    
    def getTrgLinkInfo(self, trg):
        return False, {'out': trg, 'in': self, 'dir': 'in'}
    
    def getInLinkInfo(self, trg):
        return {'out': trg, 'in': self, 'dir':'out'}

    # Копирует информацию о связях между задачами в переменную trg_links, 
    # переменная copy_in запрашивает информацию о входящих
    # переменная copy_out запрашивае информацию о исходящих 
    def getLinkCopyInfo(self, trg_links:list, param):
        res, bparam = self.getParamStruct('autocopy')
        if res:
            if bparam['blck_cp']:
                return
            else:
                copy_in = bparam['cp_in']
                copy_out = bparam['cp_out']
        copy_in = param['in']
        copy_out = param['out']
        # print('Get link copy info from',self.getName())
        if len(self.getHoldGarlands()) and copy_out:
            for ll in self.getHoldGarlands():
                res, val = ll.getTrgLinkInfo(self)
                if 'check_man' in param and param['check_man']:
                    if res and ll.manager == self.manager:
                        # print('Append:',val['out'].getName(),'->', val['in'].getName())
                        trg_links.append(val)
                elif res:
                    # print('Append:',val['out'].getName(),'->', val['in'].getName())
                    trg_links.append(val)
        if len(self.getGarlandPart()) and copy_in:
            for ll in self.getGarlandPart():
                if 'check_man' in param and param['check_man']:
                    if ll.manager == self.manager:
                        trg_links.append(self.getInLinkInfo(ll))
                else:
                    trg_links.append( self.getInLinkInfo(ll) )

    def getChildAndLinks(self, task, pparam, start_j = 0):
        # print('Get child and links for', task.getName(),'[',start_j,']')
        # print("Params:\n", pparam)
        index = 0
        branch_list = [{'branch':[task],'done':False,'parent':task.parent,'i_par':None,'idx':[],'links':[]}]
        if 'trg_tasks' in pparam:
            trg_task_names = pparam['trg_tasks']
        else:
            trg_task_names = []
        while(index < 1000):
            childs_to_add = []
            for branch in branch_list:
                trg = branch['branch'][-1]
                j = 0
                while (j < 1000 and not branch['done']):
                    if 'check_man' in pparam and pparam['check_man']:
                        childs = trg.getChilds(True)
                    else:
                        childs = trg.getChilds()
                    # print(f"Task {trg.getName()} has {len(childs)} child(ren)")
                    trg.getLinkCopyInfo(branch['links'], pparam)
                    if len(childs) == 1:
                        if childs[0].getName() not in trg_task_names:
                            branch['done'] = True
                            break
                        else:
                            branch['branch'].append(childs[0])
                            trg = childs[0]
                    elif len(childs) > 1:
                        if len(trg_task_names):
                            slct_trg_childs = []
                            for child in childs:
                                if child.getName() in trg_task_names: 
                                    slct_trg_childs.append(child)
                            if len(slct_trg_childs) == 1:
                                branch['branch'].append(slct_trg_childs[0])
                                trg = slct_trg_childs[0]
                            elif len(slct_trg_childs) > 1:
                                childs_to_add.extend(slct_trg_childs)
                                branch['done'] = True
                                break
                            else:
                                branch['done'] = True
                                break
                        else:
                            childs_to_add.extend(childs)
                            branch['done'] = True
                            break
                    else:
                        branch['done'] = True
                        break
                    j += 1
            if len(childs_to_add) == 0:
                break
            for child in childs_to_add:
                # print('Add child', child.getName())
                branch_list.append({'branch':[child],'done':False,'parent':None,'i_par':None,'idx':[],'links':[]})

            index += 1
        
        for j in range(len(branch_list)):
            trg = branch_list[j]['branch'][-1]
            # print('Apply branch:',[t.getName() for t in branch_list[j]['branch']])
            childs = trg.getChilds()
            i_out = []
            for i in range(len(branch_list)):
                if branch_list[i]['branch'][0] in childs:
                    i_out.append(i)
                    branch_list[i]['parent'] = trg
                    branch_list[i]['i_par'] = start_j + j
            branch_list[j]['idx'] = i_out
        return branch_list

    def getChildSameRange(self, trg_idx):
        index = 0
        trgs = [self]
        while(index < 1000):
            n_trgs = []
            found = False
            for trg in trgs:
                   for ch in trg.childs:
                        found = True
                        n_trgs.append(ch)
            if not found:
                break
            trgs = n_trgs
            index += 1
            if index == trg_idx:
                return n_trgs
        return []
    
    def getAllChildsRecursive(self, check_tasks = False, trgs = []):
        chain = [self]
        for child in self.childs:
            if check_tasks:
                if child in trgs:
                    chain.extend(child.getAllChildsRecursive(check_tasks, trgs))
            else:
                chain.extend(child.getAllChildsRecursive(check_tasks, trgs))
        return chain
 

    def getAllChildChains(self, max_index = -1, max_childs = -1):
        index = 0
        out = [self]
        trgs = [self]
        while(index < 1000):
            n_trgs = []
            found = False
            for trg in trgs:
                if max_childs > 0:
                    childs_cnt = 0
                    for ch in trg.childs:
                        found = True
                        n_trgs.append(ch)
                        out.append(ch)
                        childs_cnt += 1
                        if childs_cnt >= max_childs:
                            break
                else:
                    for ch in trg.childs:
                        found = True
                        n_trgs.append(ch)
                        out.append(ch)
            if not found:
                break
            trgs = n_trgs
            index += 1
            if max_index != -1 and index > max_index:
                break
        return out
    
    def getAllBuds(self):
        childs = self.getAllChildChains()
        out = []
        for task in childs:
            if len(task.getChilds()) == 0:
                out.append(task)
        return out
    
    def getChainBeforeBranching(self):
        out = self.getAllChildChains()
        par = self
        index = 0
        while(index < 1000):
            if par.parent and len(par.parent.childs) == 1:
                par = par.parent
                out.append(par)
            else:
                break
            index += 1
        return out

    def getIdxAncestorTaskByName(self, name : str):
        for idx, task in enumerate(self.getAllParents(revert_dir=True)):
            if task.getName() == name:
                return idx, task
        return 0, None

    def getAncestorByName(self, trg_name):
        if self.getName() == trg_name:
            return self
        index = 0
        task = self
        while(index < 1000):
            if  task.parent != None:
                if task.parent.getName() != trg_name:
                    task = task.parent
                else:
                    return task.parent
            else:
                break
            index += 1
        return None

    def getNewID(self) -> int:
        task_manager = TaskManager()
        self.id = task_manager.getId(self)
        return self.id


    def addChildToCrList(self, task : TaskDescription):
        self.crtasklist.append(task)

    def isSolved(self):
        return self.is_solved
    
    def checkChilds(self):
        for child in self.childs:
            if not child.isSolved():
                return False
        return True

    def getDefCond(self, idx : int) -> dict:
        return {"cond" : "None", "cur": "None", "trg": "used", "str": "None","idx":idx}

    def getChildQueuePack(self, child, idx:int = 0) ->dict:
        val = {  "type":"child", "used":False ,"name": child.getName()}
        val.update(self.getDefCond(idx))
        return val

    def getLinkQueuePack(self, info: TaskDescription) -> dict:
        val = { "name": info.target.getName(), "id":info.id,"method":info.method, "type":"link","used":False}
        val.update(self.getDefCond(idx=0))
        # print(val)
        return val
    
    def getJsonQueue(self, pack : dict) -> dict:
        if not pack:
            return {}
        if pack["type"] == "child" or pack["type"] == "link":
            # print("val:",pack)
            # if "name" not in pack:
            #     pack["name"] = val.getName()
            if 'method' in pack:
                del pack['method']
            return pack
        return {}
    
    def setParent(self, parent):
        if parent is None:
            # print('Remove parent')
            self.parent = None
            return
        else:
            pass
            # print('Set',self.getName(),'parent', parent.getName())
        if self.parent:
            self.parent.removeChild(self)

        parent.addChild(self)
        self.freezeTask()
        # self.parent = parent

    def setParentInternal(self, parent):
        self.parent = parent

    def addChild(self, child) -> bool:
        # print(f"For {self.getName()} add child {child.getName()}")
        if child not in self.childs:
            # child.setParent(self)
            # child.parent = self
            child.setParentInternal(self)
            idx = len(self.childs)
            self.childs.append(child)
            info = self.getChildQueuePack(child, idx = idx)
            self.onQueueReset(info)
            self.queue.append(info)
            return True
        return False
    
    def getPrio(self):
        return 0
    
    def setPrio(self, idx : int):
        pass

    def getTreeIdx( self ):
        pass

    def incTreeIdx( self ):
        pass

    def decTreeIdx( self ):
        pass
    
    def getChildByName(self, child_name):
        for ch in self.getChilds():
            if ch.getName() == child_name:
                return ch
            
    def getLinkedByName(self, linked_name):
        for info in self.affect_to_ext_list:
            if info.target.getName() == linked_name:
                return info.target
    
    
    def fixQueueByChildList(self):
        # print('Fix queue of', self.getName(),'by childs', [t.getName() for t in self.getChilds()], 'and links list')
        to_del = []
        for i, child in enumerate(self.childs):
            found = False
            for q in self.queue:
                if q['name'] == child.getName() and q['type'] == 'child':
                    if found:
                        to_del.append(q)
                    else:
                        found = True
            if not found:
                info = self.getChildQueuePack(child,idx=i)
                self.onQueueReset(info)
                self.queue.append(info)
        for q in self.queue:
            found = False
            for child in self.childs:
                if q['name'] == child.getName() and q['type'] == 'child':
                    found = True
            for link in self.affect_to_ext_list:
                if q['name'] == link.target.getName() and q['type'] == 'link':
                    found = True
            if not found and q not in to_del:
                to_del.append(q)
        
        for q in to_del:
            self.queue.remove(q)

        for trg in self.queue:
            if 'idx' not in trg:
                trg['idx'] = 0

        self.syncQueueToParam()

    def getHoldGarlands(self):
        return [t.target for t in self.affect_to_ext_list]
    
    def getGarlandPart(self):
        return [t.parent for t in self.by_ext_affected_list]


    def setLinkToTask(self, info : TaskDescription) -> bool:
        # print('Set link to', info.target.getName())
        self.affect_to_ext_list.append(info)
        info1 = self.getLinkQueuePack(info)
        self.onQueueReset(info1)
        found = False
        for pack in self.queue:
            if pack['type'] == 'link' and pack['name'] == info1['name']:
                found = True
        if not found:
            self.queue.append(info1)
        return True

    def resetLinkToTask(self, info : TaskDescription) -> None:
        # print('Reset link to task by', self.getName())
        # print(self.queue)
        self.affect_to_ext_list.remove(info)

    def getChildsRaw(self):
        return self.childs
    
    def getChilds(self, check_manager = False):
        if check_manager:
            return [child for child in self.childs if child.manager == self.manager]
        return self.childs.copy()
    
    def getFirstChild( self ):
        if len(self.childs) > 0:
            return self.childs[0]
        return None
    
    def getNearestParent( self, trgs = []):
        branch = self.getAllParents(revert_dir=True)
        if branch:
            for task in branch:
                if task != self and task in trgs:
                    return task
        return None
    
    def getDistanceToNearestParentFork( self ):
        branch = self.getAllParents(revert_dir=True)
        idx = 0
        for task in branch:
            if task != self and len(task.getChilds()) != 1:
                return idx - 1
            idx +=1
        return idx - 1
    
    def getDistanceToNearestChildrenFork( self ):
        idx = 0
        task = self
        while (idx < 1000):
            if len(task.getChilds()) > 1:
                return idx
            elif len(task.getChilds()) == 0:
                return idx
            else:
                task = task.getChilds()[0]
            idx += 1
        return idx
    
    def getKeyByBranching(self, task):
        return task.getPrio()
    
    def sortChilds(self):
        self.childs.sort(key=self.getKeyByBranching)



    # Возвращает пару символов для точек ветвления
    def getBranchCode(self, second) -> str:
        code_s = ""
        if len(self.getChilds()) > 1:
            # Если ветвится в точке с потомком записи в файл, то это ветвление игнорируется
            if second.checkType( 'WriteToFileParam'):
                return code_s
            # else:
            trg1 = self
            code_s += self.manager.getShortName(trg1.getType(), trg1.getName())
            trg1 = second
            code_s += self.manager.getShortName(trg1.getType(), trg1.getName())
        return code_s


    # def getCmd(self):
    #     if len(self.crtasklist) > 0:
    #         task = self.crtasklist.pop()
    #         print('Register command:' + str(task.method))
    #         return create.CreateCommand( task)
    #     return None

    def isParentFrozen(self ) -> bool:
        return self.parent.is_freeze
    
    def stdProcessUnFreeze(self, input=None):
            if self.parent:
                self.is_freeze = self.parent.is_freeze
            else:
                pass

    def updateIternal(self, input : TaskDescription = None):
        pass

    def runBeforeUpdateIternal(self, input : TaskDescription = None):
        pass
    
    def update(self, input : TaskDescription = None):
        self.stdProcessUnFreeze(input)

        self.runBeforeUpdateIternal( input )
        # print("Update=",self.getName(), "|frozen=", self.is_freeze)
        self.updateIternal(input)

        if input is None:
            # print('No input')
            self.useLinksToTask()
            # for child in self.childs:
            #     child.update()
        elif input and input.stepped:
            # print('Input stepped')
            self.useLinksToTask(stepped=True)
        else:
            # print('Input no stepped')
            self.is_freeze = True
            self.useLinksToTask()
            # for child in self.childs:
            #     child.update()

        return "","",""
    
    def setupQueue(self):
        if self.queue and not self.isQueueComplete():
            pass
        else:
            # print("Setup queue:",self.queue)
            pass


    def resetTreeQueue(self):
        trgs = [self]
        index = 0
        while(index < 1000):
            n_trgs = []
            for trg in trgs:
                trg.resetQueue()
                for ch in trg.childs:
                    n_trgs.append(ch)
            trgs = n_trgs
            index += 1

    def setTreeQueue(self):
        trgs = [self]
        index = 0
        while(index < 1000):
            n_trgs = []
            for trg in trgs:
                trg.setQueue()
                for ch in trg.childs:
                    n_trgs.append(ch)
            trgs = n_trgs
            index += 1

    def updateNameQueue(self, old_name : str, new_name : str):
        pass

    def resetQueue(self):
        # print('Reset Q for',self.getName())
        if self.queue:
            for info in self.queue:
                self.onQueueReset(info)
    
    def onQueueReset(self, info):
        # print('Reset queue from', self.getName(),'=',info)
        # print('Reset queue from', self.getName())
        info["used"] = False
        info['cur'] = info["str"]

    def setQueue(self):
        if self.queue:
            for info in self.queue:
                self.onQueueSet(info)

    def getQueue(self):
        return copy.deepcopy(self.queue)

    def setQueueRaw(self, queue):
        self.queue = queue

    def onQueueSet(self, info):
        info["used"] = True

    def printQueueInit(self):
        pass

    def onQueueCheck(self, param) -> bool:
        # print("On",self.getName(), "queue check:",param)
        # self.printQueueInit()

        if param['cond'] in ['>','<','=','!=']:
            res = True
            if isinstance(param['trg'], str):
                cur = self.findKeyParam(param['cur'])
                if param['cond'] == '=' and cur != param['trg']:
                    res = False
                elif param['cond'] == '!=' and cur == param['trg']:
                    res = False
                elif param['cur'] == 'None':
                    res = False
            elif isinstance(param['trg'], int):
                try:
                    cur = param['cur']
                    if isinstance(cur, str):
                        cur = int(self.findKeyParam(cur))
                    else:
                        cur = int(cur)   
                except:
                    print('Can\'t get value from',param['cur'],'and', self.findKeyParam(param['cur']))   
                    return False
                trg = param['trg']
                if param['cond'] == '>' and cur < trg:
                    res = False
                elif param['cond'] == '<' and cur > trg:
                    res = False
                elif param['cond'] == '=' and cur != trg:
                    res = False
                elif param['cond'] == '!=' and cur == trg:
                    res = False
                print('Check',cur,param['cond'],trg)

            if not res:
                return False
            else:
                if 'endless' in param and param['endless']:
                    print('Infinity loop!')
                    param['cur'] = param['str'] # Или возврат к исходному?

        elif param['cond'] == 'Disable':
            return False
        elif param['cond'] == 'None':
            if param['cur'] == param['trg']:
                return False
            else:
                param['cur'] = "used"
        if param['cond'] == 'for':
            print('Cond for:', param['cur'])
            try:
                if self.getName() == param['target']:
                    jp = json.loads(self.getLastMsgContent())
                else:
                    jp = json.loads(self.getAncestorByName(param['target']).getLastMsgContent())
                if not "data" in param:
                    param['data'] = jp['data']
                    param['value'] = param['data'][0]
                    param['trg'] = len(param['data'])
                    param['cur'] = 0
                    param['str'] = 0
                else:
                    if jp['data'] != param['data']:
                        param['data'] = jp['data']
                        param['value'] = param['data'][0]
                        param['trg'] = len(param['data'])
                        param['cur'] = 0
                        param['str'] = 0
                    else:
                    # print(param)
                        index = param['cur'] + 1
                        param['value'] = param['data'][index]
                        param['cur'] = index
                    # print(param)
                # else:
                    # return False
            except Exception as e:
                print("Some go wrong:", e)
                return False
        # print(self.getName(),"React on condition:",param['name'])
        param["used"] = True
        return True
    

    def syncQueueToParam(self):
        pass

    def sortKey(self, trg):
        return trg['idx']

    def sortQueue(self):
        self.queue.sort(key=self.sortKey)
        # print([[q['name'], q['idx']] for q in self.queue])

    def findNextFromQueue(self, only_check = False, trgtasknames = []):
        # print("Search for next from queue", self.getName(),':',[q['name'] for q in self.queue if 'name' in q ])
        # print('Trg tasks:', trgtasknames)
        self.sortQueue()
        if self.queue:
            for info1 in self.queue:
                if only_check:
                    info = info1.copy()
                else:
                    info = info1
                if len(trgtasknames):
                    if info["name"] in trgtasknames and info["type"] == "child" and self.onQueueCheck(info):
                        return self.getChildByName(info['name'])
                elif info["type"] == "child":
                    # print("info:", info['name'])
                    if self.onQueueCheck(info):
                        return self.getChildByName(info['name'])
        return None
    
    def getForLinkedPrompt(self):
        return self.prompt
    
    def useLinksToTask(self, stepped = False):
        res, param = self.getParamStruct('partial')
        if res:
            links = param['links']
            text_to_send = self.getForLinkedPrompt()
            input = TaskDescription(prompt=text_to_send, parent=self)
            for task in self.affect_to_ext_list:
                for link in links:
                    if link['name'] == task.target.getName():
                        if link['start'] >= 0 and link['end'] < len(text_to_send):
                            out_text = text_to_send[link['start']:link['end']]
                            input.prompt = out_text
                        input.id = task.id
                        task.method(input)
        else:
            # print('Use links',[t.getName() for t in self.getHoldGarlands()])
            input = TaskDescription(prompt=self.getForLinkedPrompt(), parent=self)
            for task in self.affect_to_ext_list:
                self.transmitInfoToLinked( task, input )
                # input.id = task.id
                # task.method(input)

    def transmitInfoToLinked( self, task : TaskDescription, input : TaskDescription ):
        input.id = task.id
        task.method(input)

    def getQueueList(self):
        return self.queue

    def isQueueComplete(self):
        if len(self.queue) > 0:
            return False
        return True

    def getNextFromQueue(self, trgtaskNames = []):
        res = self.findNextFromQueue(trgtasknames=trgtaskNames)
        # print("Get next from",self.getName(),"queue:", res)
        if res:
            return res
        res = self.getNextFromQueueRe(trgtasknames=trgtaskNames)
        # print("Get next from",self.getName(),"queue RE:", res)
        return res
        # if self.isQueueComplete():
        #     return self.getNextFromQueueRe()
        # return None
    
    def checkNextFromQueue(self, trgtaskNames = []):
        res = self.findNextFromQueue(trgtasknames=trgtaskNames, only_check=True)
        if res:
            return res
        return self.checkNextFromQueueRe(trgtasknames=trgtaskNames)
    
    def checkNextFromQueueRe(self, trgtasknames = []):
        trg = self
        index = 0
        while(index < 1000):
            if trg.isRootParent() or trg.caretaker is not None:
                return trg
            else:
                trg = trg.getParent()
                res = trg.findNextFromQueue(trgtasknames=trgtasknames, only_check=True)
                if res:
                    return res
            index +=1
        return None   
        
    def getNextFromQueueRe(self, trgtasknames = []):
        # print("Get next recursevly", self.getName())
        trg = self
        index = 0
        while(index < 1000):
            if trg.isRootParent() or trg.caretaker is not None:
                # print('Out reason: root')
                return trg
            else:
                trg = trg.getParent()
                res = trg.findNextFromQueue(trgtasknames=trgtasknames)
                if res:
                    # print('Reset from task=', res.getName())
                    res.resetTreeQueue()
                    return res
            index +=1
        # print('Out index:', index)
        return None   
    
    def getMsgInfo(self):
        return "",self.prompt_tag,""
    
    def replaceImMsgs(self, trg_old, trg_new):
        pass
    
    def getInfo(self, short = True) -> str:
        return "Some description"


    def beforeRemove(self):
        # print('Before remove')
        self.removeLinkToTask()
        if self.isRootParent():
            logger.debug('Task %s is Root',self.getName())
            # Последняя задача для дерева
            pass #Только проектер решает об удалении менеджера
        else:
            self.parent.removeChild(self)
        # print('Task',self.getName(),'have',len(self.childs),'childs')
        for child in self.childs:
            child.whenParentRemoved()

    def whenParentRemoved(self):
        # self.setParent(None)
        self.removeParent()

    def removeParent(self):
         if self.parent:
            self.parent.removeChild(self)
            self.setParent(None)

    def removeAllChilds(self):
        childs_list = self.getChilds()
        for child in childs_list:
            self.removeChild(child)
       
    def removeChild(self,child) -> bool:
        if child in self.childs:
            # print("Remove child", child.getName(),"from", self.getName())
            self.childs.remove(child)
            trg = None
            for q in self.queue:
                if q['name'] == child.getName() and q['type'] == 'child':
                    trg = q
                    break
            if trg is not None:
                self.queue.remove(trg)
            # self.queue.remove(self.getChildQueuePack(child))
            return True
        return False

    def getCountPrice(self):
        return 0,0
    
    def affectedTaskCallback(self, input : TaskDescription):
        pass

    def createLinkToTask(self, task) -> TaskDescription:
        pass
        # id = len(self.by_ext_affected_list)
        # out = TaskDescription(method=self.affectedTaskCallback, id=id, parent=task )
        # self.by_ext_affected_list.append(out)
        # task.setLinkToTask(out)
        # return out
    
    def removeLinkToTask(self):
        # print('Remove link for', self.getName())
        while len(self.by_ext_affected_list) > 0:
            input = self.by_ext_affected_list.pop()
            input.parent.resetLinkToTask(input)
        for task in self.getHoldGarlands():
            found = None
            for link in task.by_ext_affected_list:
                if link.parent == self:
                    found = link
            if found:
                found.parent.resetLinkToTask(found)
                task.by_ext_affected_list.remove(found)
            
            # task.removeLinkToTask()
    

    def completeTask(self) -> bool:
        # print(self.getName(),"=Complete Task")
        return False 
    
    def setParam(self, param):
        pass
    
    def getParam(self, param_name):
        return None
    
    def setParamStruct(self, param):
        pass
    
    def getParamList(self):
        return None
    
    def updateParamStruct(self, param_name, key,val):
        pass
    
    def updateParam2(self, param_vals : dict):
        pass

    def getParamStructChoices(self, param_name, param_key):
        return "", []

    def getParamStruct(self, param_name, only_current = False) -> tuple[bool, dict]:
        return False, None
    
    def copyAllParams(self, copy_info = False):
        return {}
    
    def getAllParams(self):
        return ""
    
    def saveAllParams(self):
        pass
    def saveAllParamsByPath(self, path : str):
        pass
    
    def getRawMsgs(self):
        return None
    
    def getTaskReport(self, report : dict):
        return report

    def getMsgs(self, except_task = [], hide_task = True, max_symbols = -1, inparam = {}):
        return None
    
    def findKeyParam(self, text: str):
        return text
    
    def getAffectingOnTask(self) -> list:
        out = []
        for pack in self.by_ext_affected_list:
            out.append(pack.parent)
        return out
    
    def getAffectedTasks(self) -> list:
        out = []
        for pack in self.affect_to_ext_list:
            out.append(pack.target)
        return out

    def checkTask(self):
        return True
    
    def getTextInfo(self, param):
        return [],'Not Response Task', []
    
    def resaveWithID(self, id : int):
        pass
    
    def getLastMsgContentRaw(self):
        return "No any content"
    
    def getLastMsgContent2(self):
        return ""
    
    def getLastMsgContent(self):
        return ""
    
    def setBranchSummary(self, summary : str):
        pass

    def getBranchSummary(self) -> str:
        return ''
    
    def getExeCommands(self):
        return False, {}
    
    def getAutoCommand(self):
        return False, []
    
    def getAutoCommand(self):
        return False, []
    
    def setAutoCommand(self, type_name, actions):
        pass
    
    def confirmExeCommands(self, outparam):
        pass
    
    def setManagerParamToTask(self, param):
        pass

    def extractTask(self):
        task1 = self.parent
        task2 = self
        task3_list = task2.getChilds()
        for task in task3_list:
            task.removeParent()
            if task1 is not None:
                task1.removeChild(self)
                task1.addChild(task)
            task.saveAllParams()

    def extractTaskList(self, del_tasks):
        buds = []
        for task in del_tasks:
            childs = task.getChilds()
            count = 0
            for c in childs:
                if c in del_tasks:
                    count +=1
            if count == 0:
                buds.append(task)
        for bud in buds:
            b_idx = 0
            trg = bud
            while (b_idx < 1000):
                if trg not in del_tasks:
                    break
                elif trg.getParent() == None:
                    break
                else:
                    trg.extractTask()
                    trg = trg.getParent()
                b_idx +=1


    def readyToGenerate(self) -> bool:
        return False
    
    def setActiveBranch(self, task ):
        pass

    def getActioner(self):
        return None
    
    def checkCurrentActionerTaskPath( self ):
        return False

    def checkActionerTaskPath( self, path : str):
        return False
    
    def setActionerTaskPath( self, path : str):
        pass

    def loadActionerTasks(self, actioners : list):
        return None
    
    def getRelatedActionersPaths( self, actpaths_list : list[str]):
        return actpaths_list

    def getLoadedActionerPath( self, actpaths_list : list[str] ):
        return actpaths_list
    
    def isUnconnectedExternalRoot( self ):
        return False
    
    def checkIsFrozenForManager(self) -> bool:
        if self.isFrozen():
            if self.checkBlock():
                return False
            elif self.getRootParent().isUnconnectedExternalRoot():
            # elif self.getRootParent().checkType('ExternalInput'):
                return False
            else:
                return True
        return False
    
    def isFrozen(self):
        return self.is_freeze

    def getFrozenCnt(self):
        if self.is_freeze:
            return 0
        return 1
    
    def getPathToRead(self):
        return False, []

    def getChoicesByParentTask(self, param : dict ):
        task = self
        index = 0
        while(index < 1000):
            task = task.getParent()
            if task == None:
                break
            else:
                param['index'] = index
                res, content = task.getTaskParamChoices(param)
                if res:
                    return res, content
            index += 1
        return False, []


    def getTaskParamChoices(self, param = {}):
        return False, []

    def getLastMsgAndParentMessage(self, hide_task = True, max_symbols = -1, param = {}):
        return ""
    
    def getLastMsgAndParent(self, hide_task = True, max_symbols = -1, param = {}, add_task_name = False):
        return False, [], self.parent
    
    def getJsonFilePath(self):
        return ""
    
    def forceResetArray( self ):
        pass

    def forceResetHash( self ):
        pass
    
    def forceCleanChat(self):
        pass

    def getCopyInfo(self, param):
        task = self
        if 'reqSraw' in param and param['reqSraw']:
            prompt=task.getPromptContentForCopyConverted() 
        else:
            prompt=task.getPromptContentForCopy() 
        prompt_tag=task.getLastMsgRole()
        trg_type = task.getType()
        param_task = task.copyAllParams(True)
        prio = task.getPrio()
        parent_name = ""
        if self.getParent():
            parent_name = self.getParent().getName()
        return {
            "prompt":prompt,
            "role":prompt_tag,
            "trg_type": trg_type,
            "params" : param_task,
            "prio": prio,
            "trgtaskname": self.getName(),
            "parent": parent_name
        }
    
    def isForcedBlocked( self ):
        return False

    def setForcedBlockStatus( self, status : bool ):
        pass

    def disableForcedBlockStatus( self ):
        pass
    
    def setUserConsentForBlockChange( self, consent : bool ):
        pass

    def getReadyToBlockChange (self):
        return False

    def checkBlock(self):
        return self.block_on
    
    def blockTask(self):
        self.block_on = True
    
    def unBlockTask(self):
        self.block_on = False
    
    def blockChildren(self):
        self.blockTask()
        for task in self.getAllChildChains():
            task.blockTask()
            for linked in task.getHoldGarlands():
                linked.blockLinked()

    def blockLinked( self ):
        return self.blockChildren()
    

    def getForwardRelationTasksChain( self , max_idx = 500):
        trg_task = self
        childs = trg_task.getAllChildChains()
        # out_tasks = copy.deepcopy( childs )
        out_tasks = [ch for ch in childs if ch != self]
        idx = 0
        while idx < max_idx:
            # print('Try range:', idx)
            new_childs = []
            for child in childs:
                for linked in child.getHoldGarlands():
                    linked_childs = linked.getAllChildChains()
                    for lch in linked_childs:
                        if lch not in new_childs and lch not in out_tasks:
                            new_childs.append(lch)
                        if lch not in out_tasks:
                            out_tasks.append(lch)
            if len(new_childs) == 0:
                break
            else:
                childs = new_childs
            idx += 1
        return out_tasks
 


    def unBlockChildren(self):
        self.unBlockTask()
        realtedtasks = self.getForwardRelationTasksChain()
        for task in realtedtasks:
            task.unBlockTask()
            # for linked in task.getHoldGarlands():
                # linked.unBlockChildren()
    
    def clearRecordParam(self):
        pass

    def checkTags( self, tags : list[str]):
        return False
    
    def getParentByTags( self, tags : list[str]):
        for task in self.getAllParents(revert_dir=True):
            if task.checkTags( tags):
                return task
        return None
    
    def getChildByTags( self, tags : list[str]):
        for task in self.getAllChildChains():
            if task.checkTags( tags):
                return task
        return None
    
    def checkParentMsgList(self, update = False, remove = True, save_curr = True) -> bool:
        return True
    
    def afterActionerUpdateStep( self, opt = {}):
        pass

    def updateAutoCommand2param( self, cmd : dict):
        pass
    def removeAutoCommandFromparam( self, cmd : dict):
        pass
    def clearAutoCommand2param( self ):
        pass
    def saveDictBuffer( self, cmd : dict):
        pass
    def clearDictBuffer( self):
        pass
    def checkDictBuffer ( self ):
        return False
    
    def getAutoActCmdAndSetStatus( self, aa_idx : int, status = "accepted"):
        return None
    
    def getAutoActCmdByStatus ( self, aa_status : int, remove = False ) -> list[dict]:
        return []

    def setAutoActCmdStatus( self, aa_idx : int, aa_status : int ):
        pass
    def removeAutoActCmdByIndex(self, aa_idxs : list[int]):
        pass

    def getExtTreeTaskCmds(self, filter_on = False, min_value = 5):
        return []
    
    def forceExeExtTreeTaskCmds( self, filter_on = False, min_value = 5 ):
        pass

    def preExeCmds( self , param : dict):
        pass
    
    def exeExTreeTaskCmds( self, cmds : list[dict] ):
        return "Can not run ext tree task json cmds"
    
    def removeJsonTaskCmds( self, cmds ):
        pass

    def getExternalActionerTask( self ):
        return False, "", ""
    
    def generateCommandFromTask( self ):
        pass

    def updateGeneratedAction ( self ):
        pass
    def checkAutoActCmds(self):
        return False

    def getExtTreeArchivePaths( self ):
        return []

    def saveExtTreeProject(self, path):
        pass

    def loadExtTreeProject( self, path):
        return False
    
    def setExtTreeSessionId( self, session_id : str):
        pass
    
    def reloadTaskActioner(self, actioners : list ):
        pass
    def checkSign( self, sign_info : dict):
        pass
    def setSign( self, actioner_info = "", trg_task_name = "" ):
        pass
    def resetSign( self ):
        pass

    def addInfoForOneGenslidesCommand( self, cmd : dict ):
        return False, {}, ""
    
    def addInfoForGenslidesCommand( self, cmds : list ):
        return False, [], ""
    
    def getLabelDescription( self ):
        return False, ""
    
    def isExternalInput( self ):
        return False
    
    def getJsonCmdGroup( self, group_name : str):
        return ""

    def loadFromArchive( self, path_to_template, sync = True, archive_save_path = ""):
        return False
    
    def saveProjectByPath(self, path_to_file : str):
        return "Failed"
    def updateUpdationInfo( self, info : str ):
        pass
    def setAutoExeResult( self ):
        pass
    def checkAutoExeResult( self ):
        return False
    def resetAutoExeResult( self ):
        pass

    def getManager( self):
        return self.manager
