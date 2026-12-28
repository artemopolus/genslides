from genslides.task.base import BaseTask, TaskManager
from genslides.task.base import TaskDescription

import genslides.utils.reqhelper as ReqHelper
import genslides.utils.request as Requester
import genslides.utils.browser as Browser
import genslides.utils.browser as WebBrowser
import genslides.utils.readfileman as Reader
import genslides.utils.filemanager as FileMan

from genslides.utils.searcher import GoogleApiSearcher

from genslides.utils.llmodel import LLModel

import genslides.utils.savedata as savedata
import genslides.utils.writer as wr
from genslides.utils.loader import Loader
from genslides.utils.llmodel import LLModel


import json
import os
from os import listdir
from os.path import isfile, join
import pprint
import re
import time
import ast
import genslides.utils.finder as finder
import genslides.task_tools.array as ar
import genslides.task_tools.records as rd
import genslides.task_tools.actions as Actions
import genslides.task_tools.text as Txt
import genslides.task_tools.cmds as CommandTool
import genslides.task_tools.json as Jtasktool
import copy
import tempfile
from datetime import datetime

import logging

logger = logging.getLogger(__name__)


class TextTask(BaseTask):
    def __init__(self, task_info: TaskDescription, type='None') -> None:
        self.update_info : str = ""
        self.checkparentsettrue = False
        self.msg_list = []
        self.params = task_info.params
        self.updateUpdationInfo('Initiate task\n')
        # print('Get params', self.params)
        super().__init__(task_info, type)

        # print("Type=", self.getType())

        self.path = self.getPath()
        self.copyParentMsg()

        # print('Get params to', self.getName(),':\n', task_info.params)


        # print('Path to my file=', self.path)

        self.caretaker = None

        # print('Input params',task_info.params)
        # print('Task params',self.params)
        self.updateParam2({'type':'task_creation','time':savedata.getTimeForSaving()})       
        self.updateParam2({'type':'branch','code':self.getBranchCodeTag()})       
        self.updateParam2({'type':'outexttreetask','links':[]})       
        self.stdProcessUnFreeze()

        self.onMsgDiffCallbacks = []

    def saveUpdationInfo( self ):
        self.setParamStruct({
            "type":"onupdate_result",
            "time": savedata.getTimeForSaving(),
            "frozen": self.is_freeze,
            "blocked": self.block_on,
            "info": self.update_info
        })

    def resetUpdationInfo( self ):
        self.update_info = ""

    def getTimeInfo ( self ):
        now = datetime.now()
        return  now.strftime("%Y-%m-%d %H:%M:%S.%f") 

    def updateUpdationInfo( self, info : str ):
        # print(info)
        self.update_info += self.getTimeInfo() +":  " + info + "\n"

    def registerOnMsgDiffCallback ( self, callback):
        if callable(callback):  # Проверяем, что callback является вызываемой функцией
            self.onMsgDiffCallbacks.append(callback)
        else:
            raise TypeError("Callback должен быть вызываемой функцией")

    def unRegisterOnMsgDiffCallback ( self, callback):
        """Метод для удаления зарегистрированной функции обратного вызова."""
        if callback in self.onMsgDiffCallbacks:
            self.onMsgDiffCallbacks.remove(callback)

    def setCheckParentForce(self, val : bool):
        self.checkparentsettrue = val

    def onEmptyMsgListAction(self):
        # print('On empty msg list', self.getName())
        pass

    def onExistedMsgListAction(self, msg_list_from_file):
        pass

    def loadInitParam(self):
        init_params = self.reqhelper.getParams(self.getType())
        for param in init_params:
            if 'type' in param:
                found = False
                for p in self.params:
                    if 'type' and p['type'] == param['type']:
                        found = True
                        break
                if not found:
                    self.setParamStruct(param)

    def getNameForDrawing(self) -> str:
        res, param = self.getParamStruct("label", True)
        if res:
            label = self.findKeyParam(param["text"])
            return label
        return super().getNameForDrawing()

    
    def addChild(self, child) -> bool:
        # if self.getName() == 'Response250':
        #     print('---')
        #     print('Add child', child.getName(),'to',self.getName())
        #     self.printQueueInit()
        #     print('---')
        if super().addChild(child):
            # print('Add child', child.getName(),'to',self.getName())
            self.syncQueueToParam()
            res, pparam = self.getParamStruct('bud', only_current=True)
            if res:
                child_tasks = child.getAllChildChains()
                for task in child_tasks:
                    if len(task.getChilds()) == 0:
                        tparam = {'type':'bud','text': pparam['text'],'branch':task.getBranchCodeTag()}
                        task.setParamStruct(tparam)
                self.rmParamStructByName('bud')
            self.updateParam2({'type':'branch','code':self.getBranchCodeTag()})       

            self.saveJsonToFile(self.msg_list)
            return True
        return False
    
    def getPrio(self):
        if self.parent is None:
            return super().getPrio()
        pparam = self.parent.getAllParams()
        for p in pparam:
            if 'type' in p and p['type'] == 'child' and p['name'] == self.getName():
                return p['idx']
        return super().getPrio()
    
    def getTreeIdx(self):
        cur_tree = self.getRootParent()
        sres, sparam = cur_tree.getParamStruct('tree_step', True)
        if sres:
            return sparam['idx']
        return 0
    
    def incTreeIdx(self):
        cur_tree = self.getRootParent()
        sres, sparam = cur_tree.getParamStruct('tree_step', True)
        if sres:
            idx = sparam['idx']
            if idx != 0:
                idx -= 1
            cur_tree.updateParamStruct(param_name='tree_step',key='idx', val=idx)
        return super().incTreeIdx()
    
    def decTreeIdx(self):
        cur_tree = self.getRootParent()
        sres, sparam = cur_tree.getParamStruct('tree_step', True)
        if sres:
            idx = sparam['idx']
            # if idx != 0:
            idx += 1
            cur_tree.updateParamStruct(param_name='tree_step',key='idx', val=idx)

        return super().decTreeIdx()
    
    def getQueueParam(self) -> dict:
        par = self.getParent()
        if par:
            pparams = par.getAllParams()
            for p in pparams:
                if 'type' in p and p['type'] == 'child' and p['name'] == self.getName():
                    return p
        return {}

    def setQueueParam(self, qparam) -> dict:
        if 'type' in qparam and qparam['type'] == 'child' and qparam['name'] == self.getName():
            par = self.getParent()
            if par:
                pparams = par.params
                for p in pparams:
                    if 'type' in p and p['type'] == 'child' and p['name'] == self.getName():
                        p.update(qparam)
                        par.saveAllParams()
                        return
                        
    
    def setPrio(self, idx : int):
        if self.parent is None:
            return super().setPrio(idx)
        for p in self.getParent().params:
            if 'type' in p and p['type'] == 'child' and p['name'] == self.getName():
                p['idx'] = idx
        self.getParent().saveAllParams()
        return super().setPrio(idx)

    
    def removeChild(self,child) -> bool:
        # print('Remove child', child.getName())
        if super().removeChild(child):
            self.syncQueueToParam()
            trg =  None
            for param in self.params:
                if "type" in param and "name" in param and param['type'] == 'child' and param['name'] == child.getName():
                    trg = param
            # print("Remove from param", trg)
            if trg is not None and trg in self.params:
                self.params.remove(trg)
            # self.printQueueInit()
            self.saveJsonToFile(self.msg_list)
            return True
        return False
    
    def resetLinkToTask(self, info : TaskDescription) -> None:
        super().resetLinkToTask(info)
        trg = None
        for p in self.params:
            if p['type'] == 'link' and p['name'] == info.target.getName():
                # print('Remove link to',info.target.getName())
                trg = p
                break
        if trg is not None:
            self.params.remove(trg)
        self.syncParamToQueue()
        self.saveAllParams()



    def fixQueueByChildList(self):
        # print('Fix queue by child list')
        super().fixQueueByChildList()
        q_names = [q['name'] for q in self.queue if 'name' in q]
        to_del = []
        used_names = []
        for param in self.params:
            if 'type' in param and param['type'] == 'child' and 'name' in param:
                name = param['name']
                if name in used_names:
                    to_del.append(param)
                else:
                    used_names.append(name)
                if name not in q_names:
                    to_del.append(param)
        for p in to_del:
            self.params.remove(p)
        self.syncQueueToParam()
    
    def printQueueInit(self):
        # print("Print queue init",self.getName())
        q_names = [q["name"] for q in self.queue if 'name' in q]
        p_names = [p["name"] for p in self.params if "name" in p]
        c_names = [ch.getName() for ch in self.getChilds()]
        print("Queue:", q_names)
        print("Params:", p_names)
        print("Childs:", c_names)
 
    def updateNameQueue(self, old_name : str, new_name : str):
        # if self.getName() == 'Response250':
        #     print(self.getName(), 'update queue name:',old_name,'=>', new_name)
        if old_name == new_name:
            return
        trg = None
        # print("queue:", self.queue)
        # print("params:", self.params)
        found = False
        for param in self.params:
            if "type" in param and "name" in param and param["name"] == new_name:
                found = True
        if not found:
            for param in self.params:
                  if "type" in param and "name" in param and param["name"] == old_name:
                       param["name"] = new_name
        else:
            for param in self.params:
                  if "type" in param and "name" in param and param["name"] == old_name:
                      trg = param
 
        # print("Delete param:",trg)
        if trg:
            self.params.remove(trg)
        #     for info in self.queue:
        #         if info["name"] == old_name:
        #             trg = info
        # if trg:
        #     self.queue.remove(trg)
        self.syncParamToQueue()
        # print("queue:", self.queue)
        # print("params:", self.params)
        # self.printQueueInit()
       
        self.saveJsonToFile(self.msg_list)

    def getChildQueuePack(self, child, idx) -> dict:
        for param in self.params:
            if "type" in param and param["type"] == "child" and "name" in param and param["name"] == child.getName():
                out = param.copy()
                return out
        pack = super().getChildQueuePack(child, idx)
        # print("pack:",pack)
        # print('Append to', self.getName(),'pack', child.getName())
        # self.params.append(self.getJsonQueue(pack))
        return pack
    
    def getLinkQueuePack(self, info: TaskDescription) -> dict:
        # print('Check param link queue pack')
        for param in self.params:
            if "type" in param and param["type"] == "link" and "name" in param and param["name"] == info.target.getName():
                out = param.copy()
                return out
        pack = super().getLinkQueuePack(info)
        # print('Get default link queue pack',pack)
        self.params.append(self.getJsonQueue(pack))
        return pack
    
    def syncParamToQueue(self):
        # if self.getName() == 'SetOptions41':
        #     print('Sync', self.getName(), 'param to queue')
        #     print('Init param=', self.params)
        for param in self.params:
            if "type" in param:
                if param['type'] == 'child' or param['type'] == 'link':
                    found = False
                    for q in self.queue:
                        try:
                            if q["name"] == param["name"]:
                                q.update(param)
                                found = True
                        except:
                            pass
                    if not found:
                        self.queue.append(param)
        qd = []
        for q in self.queue:
            if 'name' in q:
                found = False
                for param in self.params:
                    if 'name' in param and param['name'] == q['name']:
                        found = True
                if not found:
                    qd.append(q)
        
        for q in qd:
            self.queue.remove(q)
        # print('After sync param=', self.params)
    
    def syncQueueToParam(self):
        for pack in self.queue:
            found = False
            for param in self.params:
                if "type" in param  and "name" in param and 'name' in pack and param["name"] == pack["name"]:
                    if param["type"] == "child":
                        pass
                    elif param["type"] == "link":
                        pass
                    else:
                        continue
                    param.update(self.getJsonQueue(pack))
                    found = True
                    break
            if not found:
                # print('Append to', self.getName(),'pack',pack["name"])
                self.params.append(self.getJsonQueue(pack))
        # if self.getName() == 'SetOptions41':
        #     print("Sync",self.getName(),"queue to param")
        #     print('Param', self.params)
        #     print('Queue:', self.queue)
        self.saveJsonToFile(self.msg_list)

    def onQueueReset(self, info):
        # print("Queue reset")
        super().onQueueReset(info)
        # self.syncQueueToParam()

    def onQueueCheck(self, param) -> bool:
        # print('On queue check')
        if super().onQueueCheck(param):
            self.syncQueueToParam()
            return True
        return False
    
    def getMsgsText ( self ):
        input_msgs = self.getParent().getMsgs(inparam={'goal':'check'})
        return ' '.join( [m['content'] for m in input_msgs] ) 
    
    def checkSign( self, sign_info : dict):
        tres, tparam = self.getParamStruct("tag", only_current=True)
        if tres:
            sname = sign_info.get("name","")
            sid = sign_info.get("id","")
            if sname == tparam.get("name","") and sid == sign_info.get("id",""):
                return True
        return False

    def setSign( self, actioner_info = "", trg_task_name = "" ):
        tres, tparam = self.getParamStruct("tag", only_current=True)
        if tres:
            content = actioner_info + self.getName() + self.getTimeInfo() + self.getLastMsgContent()
            tparam["sign"] = \
            {
                "name": self.getName(),
                "id" : Txt.compute_sha256_hash(content),
                "on_reject": trg_task_name,
                "active":True
            }
        else:
            return
        self.setParamStruct( tparam )

    def resetSign( self ):
        tres, tparam = self.getParamStruct("tag", only_current=True)
        if tres and "sign" in tparam:
            tparam["sign"]["active"] = False
            self.setParamStruct( tparam )

   
    def calculateMsgsHash( self ):
        text_msgs = self.getMsgsText()
        return Txt.compute_sha256_hash( text_msgs ), text_msgs

    def checkParentMsgList(self, update = False, remove = True, save_curr = True) -> bool:
        res, param = self.getParamStruct("check", only_current=True)
        if res and self.getParent() and param['check'] != 'std':
            # input_msgs = self.getParent().getMsgs(inparam={'goal':'check'})
            # text_msgs = ' '.join( [m['content'] for m in input_msgs] ) 
            # hash_msgs = Txt.compute_sha256_hash( text_msgs )
            hash_msgs, text_msgs = self.calculateMsgsHash()
            if param['hash'] != hash_msgs:
                res, msg, par = self.getParent().getLastMsgAndParent()
                diff = [{"name":self.getParent().getName(),"idx": 0,"msg":msg}]
                for callback in self.onMsgDiffCallbacks:
                    callback(diff)
                if 'track_hash' in param and param['track_hash']:
                    if 'old_text_hash' in param:
                        self.updateParamStruct("check","old_text_hash",param['curr_text_hash'])
                    else:
                        self.updateParamStruct("check","old_text_hash","")
                    self.updateParamStruct("check","curr_text_hash",text_msgs)

                self.updateParamStruct("check","hash",hash_msgs)
                self.updateUpdationInfo("HASH not same")
                return False
            else:
                if 'track_hash' in param and param['track_hash']:
                    self.updateParamStruct("check","old_text_hash", text_msgs)
                    self.updateParamStruct("check","curr_text_hash",text_msgs)
                self.updateUpdationInfo("HASH is same")
                return True
        if self.checkparentsettrue:
            return True
        if self.parent:
            # print('Check msg list of',self.getName(),'with', self.parent.getName())
            trg = self.getParent().getMsgList()
            src = self.getMsgList()
            last = None
            if len(src) > 0 and remove:
                last = src.pop()
            if trg != src:
                diff = [{"name":self.getName(),"idx": idx,"msg":t} for idx, t in enumerate( trg ) if t not in src]
                # dif2 = [t for t in src if t not in trg]
                # print('Diff:', diff)
                # print('Diff:', dif2)
                if update:
                    if last and save_curr:
                        trg.append(last)
                    self.setMsgList( trg )
                for callback in self.onMsgDiffCallbacks:
                    callback(diff)
                return False
        return True
    
    def getPromptContentForCopy(self):
    # Сделать отдельную функцию для получения последнего сообщения и переопределить его в SetOptions и ExtProject. В противном случае, при редактировании будут отображаться не те данные, которые были введены изначально. Дублирует по свойствам getLastMsgContent, но замена может повлиять на многие функции, поэтому оставляем изменение к следующеему этапу тестирования.
        if len(self.msg_list) > 0:
            return self.msg_list[-1]["content"]
        else:
            return ""
        
    def getPromptContentForCopyConverted(self):
        if len(self.msg_list) > 0:
            return self.findKeyParam( self.msg_list[-1]["content"])
        else:
            return ""
   
    def getPromptRoleForCopyConverted(self):
        if len(self.msg_list) > 0:
            return self.findKeyParam( self.msg_list[-1]["role"])
        else:
            return ""
 
    def getLastMsgContentRaw(self):
        if len(self.msg_list) > 0:
            return self.getRawMsgs()[-1]['content']
        else:
            return ""

    def getLastMsgContent2(self):
        if len(self.msg_list) > 0:
            content = self.findKeyParam ( self.getRawMsgs()[-1]['content'] )
            cres, cparam = self.getParamStruct("finder")
            if cres:
                content = cparam.get("prefix","") + content + cparam.get("suffix","")
            return content
        else:
            return ""

    def getLastMsgContent(self):
        if isinstance(self.msg_list, list) and len(self.msg_list) > 0 and isinstance(self.msg_list[-1], dict):
            out = self.msg_list[-1].get("content","Empty")
            if isinstance( out, str ):
                return out
        return "Empty"
    
    def getLastMsgRole(self):
        return self.prompt_tag
        # if len(self.msg_list) > 0:
            # return self.msg_list[-1]["role"]
        # return "None"
    
    def setMsgList(self, msgs):
        self.msg_list = msgs

    def getMsgList(self):
        return copy.deepcopy(self.msg_list)
    
    def getParentMsgList( self ):
        parent = self.getParent()
        if parent:
            if parent.checkType("SetOptions") and parent.getParent():
                return parent.getParent().getMsgList()
            return parent.getMsgList()
        return []

    def getRawMsgs(self):
        return self.msg_list.copy()
    
   
    def getRawParentMsgs(self):
        if self.parent is None:
            return []
        else:
            out =  self.parent.msg_list.copy()
            return out
 
    def copyParentMsg(self):
        self.msg_list = self.getRawParentMsgs()

    def correctContentBySymbols(self, param, content):
        if "Default" in param['max_per_task']:
            if len(content) > param['max_per_task']['Default']:
                return content[0: param['max_per_task']['Default']] + "..."
        return content
    
    def getLastMsgAndParentMessage(self, hide_task = True, max_symbols = -1, param = {}):
        res, content, parent = self.getLastMsgAndParent(hide_task, max_symbols, param)
        return content[0]["content"]
        
    def getLastMsgAndParent(self, hide_task = True, max_symbols = -1, param = {}, add_task_name = False):
        if hide_task:
            res, pparam = self.getParamStruct('hidden', only_current=True)
            if res and pparam['hidden']:
                return False, [], self.parent
            elif res and 'hide_from_hash' in pparam and pparam['hide_from_hash'] and 'goal' in param and param['goal'] == 'hash':
                return False, [], self.parent
        if 'goal' in param and param['goal'] == 'check':
            cres, cparam = self.getParamStruct('hidden', only_current=True)
            if cres and 'check' in cparam and not cparam['check']:
                return False, [], self.getParent()
            elif cres and 'hide_from_hash' in cparam and cparam['hide_from_hash']:
                return False, [], self.getParent()
        if 'exclude' in param and isinstance(param['exclude'], list):
            for task_type in param['exclude']:
                if self.checkType(task_type) or \
                    self.getName() == task_type:
                    return False, [], self.getParent()
        # можно получать не только последнее сообщение, но и группировать несколько сообщений по ролям
        content = self.findKeyParam(self.getLastMsgContent())
        if  param.get("viz_only", False):
            vres, vparam = self.getParamStruct("json_viz", True)
            if vres and vparam.get("opt","") == "level_restricted":
                msg_text = content
                jres, jobj, jreport = Loader.loadJsonFromTextStr( msg_text )
                if jres:
                    self.updateUpdationInfo(f"Try to shorten json")
                    converted_jobj = Loader.shorten_dict( jobj, vparam.get("max_symbols", 20), vparam.get("max_level",3), vparam.get("max_list_items",-1))
                    content = Loader.convJsonToText( converted_jobj, indent= 3 )
                else:
                    self.updateUpdationInfo(f"Error on json short: {jreport}")
        hres, hparam = self.getParamStruct('attention', only_current=True)
        if hres:
            if hparam['end'] == -1:
                max_smbls = len(content)
            else:
                max_smbls = min(len(content), hparam['end'])
            min_smbls = min(max_smbls, hparam['start'])
            content = content[min_smbls : max_smbls]
        if "max_per_task" in param:
            content = self.correctContentBySymbols(param, content)
        elif max_symbols > -1 and len(content) > max_symbols:
            text = content[0: max_symbols]
            text += "\n\n\n...\nText length: " + str(len(content)) + " symbol(s)"
            content = text
        cres, cparam = self.getParamStruct("finder")
        if cres:
            content = self.findKeyParam(cparam.get("prefix","")) + content + self.findKeyParam(cparam.get("suffix",""))

        if "prefixsuffix" in param:
            if param["prefixsuffix"] == "short":
                content = f"[{self.getShortName()}] " + content
        elif "prefix" in param:
            if param["prefix"] == "name":
                prefix = self.getName()
            elif param["prefix"] == "short_name":
                prefix = f"[{self.getShortName()}] "
            else:
                prefix = ""
            content = prefix + content

        pack = {"role":self.getLastMsgRole(), 
                "content": content}
        if add_task_name:
            pack["name"] = self.getName()
        elif "add_task_name" in param:
            if param["add_task_name"] == "short":
                pack["name"] = self.getShortName()
            else:
                pack["name"] = self.getShortName()

        if param.get("add_auto_param",False):
            eres, eparam = self.getParamStruct("auto_exe_result", True)
            additional_parameters = {}
            if eres:
                additional_parameters.update(eparam)
            target_param_names = self.getParamNames( "cs_gs_" )
            for p_name in target_param_names:
                res, p_param = self.getParamStruct(p_name, True)
                param = copy.deepcopy(p_param)
                if res and isinstance(param, dict):
                    for k, v in param.items():
                        if k == 'tool_calls' and k in additional_parameters and isinstance(additional_parameters[k], list) and isinstance(v, list):
                            additional_parameters[k].extend(v)
                        else:
                            additional_parameters[k] = v
            if "type" in additional_parameters:
                additional_parameters.pop("type")
            pack.update( additional_parameters )
        if param.get("add_priority", False):
            tres, tparam = self.getParamStruct('tag', only_current=True)
            if tres:
                if "priority" in tparam:
                    pack["priority"] = tparam["priority"]
        
        val = [pack]
        if "attach" in param and param["attach"]:
            ares, aparam = self.getParamStruct("attach", only_current=True)
            if ares:
                pack["attach"] = {"category": self.findKeyParam(aparam["category"]),
                                  "content": self.findKeyParam(aparam["content"])}
        if self.parent != None:
            self.parent.setActiveBranch(self)
        return True, val, self.parent

   
    def freeTaskByParentCode(self):
        pass

    def getParentForFinder(self):
        return self.getParent()

    def getParentForRaw(self):
        return self.getParent()
    
    def getLastMsgContentForRawDial(self):
        return self.getLastMsgContent()
    
    def getLastMsgAndParentRaw(self, idx : int) -> list[bool, list, BaseTask]:
        idx += 1
        content = '[[parent_' + str(idx) + ':msg_content]]\n' if idx != 1 else '[[parent:msg_content]]\n'
        content += self.getName() + '\n'
        if len(self.getGarlandPart()):
            content += ','.join([t.getName() for t in self.getGarlandPart()]) + '->' + self.getName() + '\n'
        if len(self.getHoldGarlands()):
            content += self.getName() + '->' + ','.join([t.getName() for t in self.getHoldGarlands()]) + '\n'
        content += '\n\n---\n\n'
        content += self.getLastMsgContentForRawDial()
        content +='\n'
        val = [{"role":self.getLastMsgRole(), 
                "content": content}]
        if self.parent != None:
            self.parent.setActiveBranch(self)
        return True, val, self.getParentForRaw()

    def getMsgByIndex(self, i_trg):
        task = self
        index = 0
        while(index < 1000):
            res, msg, par = task.getLastMsgAndParent()
            if res and i_trg == index:
                # print(task.getName(),"give", len(msg), "msg to", out)
                return True, msg
            if par is None:
                break
            else:
                task = par
            index += 1
        return False, None
    
    def replaceImMsgs(self, trg_old, trg_new):
        for msg in self.msg_list:
            text = msg['content']
            text.replace(trg_old, trg_new)
            msg['content'] = text

    def getTaskReport(self, report):
        chats = report.get("chats",[])
        pars : list[BaseTask] = self.getAllParents()
        subreport = {
            "chain": "-".join([p.getName() for p in pars]),
            "chat": self.getMsgs()
        }
        chats.append(subreport)
        for par in pars:
            if par != self:
                report = par.getTaskReport( report )
        return super().getTaskReport(report)
 
    def getMsgs(self, except_task = [], hide_task = True, max_symbols = -1, inparam = {}, add_task_name = False):
        # print(f"Get msgs from {self.getName()}")
        rres, rparam = self.getParamStruct("response")
        if rres and "restricted_index" in rparam and rparam["restricted_index"]:
            target_index = rparam["index"]
        else:
            target_index = -1
        if rres and "excld_task" in rparam:
            except_task = rparam["excld_task"].split(",")
            for task_name in except_task:
                task_name.replace(" ","")
        task = self
        index = 0
        out = []
        mres, mparam = self.getParamStruct("message")
        # self.updateUpdationInfo(f"Excl list:{except_task}")
        # TODO: вставить удаление всех системных промптов за исключением ближайщего? Системный промпт вставляется в самое начало диалога
        while(index < 1000):
            res, msg, par = task.getLastMsgAndParent(hide_task, max_symbols, inparam, add_task_name)
            if res and task.getName() not in except_task:
                if mres and mparam["autoconnect"] and len(out) and len(msg) and out[0]["role"] == msg[-1]["role"]:
                        # print(index, " ", task.getName(),"give", len(msg), "msgs") 
                        # print("chat:",len(out), "role", out[0]["role"])
                        # print("mesg:",len(msg), "role", msg[-1]["role"])
                        text = mparam["prefix"] + msg[-1]["content"] + mparam["suffix"]
                        text += out[0]["content"]
                        out[0]["content"] = text
                else:
                    # print(f"Extend by {task.getName()}")
                    msg.extend(out)
                    out = msg
            elif task.getName() in except_task:
                self.updateUpdationInfo(f"Ignore {task.getName()} task")
                # print(index, task.getName(),'give',len(out))
            if par is None:
                break
            elif target_index != -1 and index >= target_index:
                break
            else:
                task = par
            index += 1
        if rres:
            system_first = rparam.get("system_first", "none")
            if system_first != "none":
                target_role = rparam.get("system_mark","system")
                trgs = [d for d in out if d.get("role") == target_role]
                others = [d for d in out if d.get("role") != target_role]
                if system_first == "only_last":
                    return trgs[-1:] + others
                else:
                    return trgs + others
        return out


    def getRawMsgsInfo(self, except_task = []):
        task = self
        index = 0
        out = []
        while(index < 1000):
            res, msg, par = task.getLastMsgAndParentRaw(index)
            if res and task.getName() not in except_task:
                # print(task.getName(),"give", len(msg), "msg")
                msg.extend(out)
                out = msg
            if par is None:
                break
            else:
                task = par
            index += 1

        return out

    def appendPrompt( self, text :str):
        parent_msgs = self.getRawParentMsgs()
        parent_msgs.append({
            "role":self.getTagPrompt(),
            "content":text
        })
        self.setMsgList(parent_msgs)
       
    def appendMessage(self, message : dict):
        if "role" in message and "content" in message:
            parent_msgs = self.getRawParentMsgs()
            parent_msgs.append(message)
            self.setMsgList(parent_msgs)

        
    def forceCleanChildsChat(self):
        chs4clean = self.childs
        index = 0
        while(index < 1000 and len(chs4clean) > 0):
            chs4clean_next = []
            for child in chs4clean:
                child.forceCleanChat()
                for ch in child.childs:
                    chs4clean_next.append(ch)
            chs4clean = chs4clean_next.copy()

    def getCountPrice(self):
        # text = ""
        # for msg in self.getMsgs():
        #     text += msg["content"]

        res, param = self.getParamStruct('model')
        if res:
            chat = LLModel(param)
        else:
            chat = LLModel()
        # return chat.getPrice(text)
        return chat.getPriceFromMsgs(self.getMsgs())
    
    def getUsedTasks(self) -> list:
        msgs = self.getMsgs()
        res, param = self.getParamStruct('model')
        if res:
            chat = LLModel(param)
        else:
            chat = LLModel()
        trg_msgs = chat.checkTokens(msgs)
       
        par_tasks = self.getAllParents()
        out = []
        for par in par_tasks:
            par_msgs = par.getMsgs()
            found = False
            for msg in par_msgs:
                if msg in trg_msgs:
                    found = True
                    break
            if not found:
                break
            else:
                out.append(par)
        return out
    
    def setManager(self, manager):
        super().setManager(manager)
        self.removeJsonFile()
        self.path = self.getPath()
        self.saveJsonToFile(self.msg_list)


    def getPath(self) -> str:
        # проверять имена не только файлов в текущей папке, но и все имена задач менеджера, которые могут быть подключены как 
        mypath = self.manager.getPath()
        mypath = Loader.getUniPath(mypath)
        wr.checkFolderPathAndCreate(mypath)
        onlyfiles = [f for f in listdir(mypath) if isfile(join(mypath, f))]
        if self.getName() == '':
            self.setName( self.getType() + str(self.id))
        # print("Start Name =", self.name)
        name = self.name + self.manager.getTaskExtention()
        found = False
        n = self.name
        names = [t.getName() for t in self.manager.task_list]
        while not found:
            if name in onlyfiles:
                n = self.getType() + str(self.getNewID())
                name = n + self.manager.getTaskExtention()
            else:
                if n in names:
                    n = self.getType() + str(self.getNewID())
                    name = n + self.manager.getTaskExtention()
                else:
                    found = True
                # print("Res Name=", n)
                    self.setName(n)
        return os.path.join( mypath, name)

    def getJson(self):
        return self.getJsonMsg(self.msg_list)
    
    def resaveWithID(self, id : int):
        self.id = id
        old_path = self.path
        self.path = self.getPath()
        print('Rewrite',old_path,'to', self.path)
        os.remove(old_path)
        self.saveAllParams()
    
    def saveAllParams(self):
        self.saveJsonToFile(self.msg_list)
 
    def saveAllParamsByPath(self, path : str):
        resp_json_out = self.getJsonMsg(self.msg_list)
        try:
            with open(path, 'w') as f:
                json.dump(resp_json_out, f, indent=1)
        except Exception as e:
            print('Can\'t save json file:', e)

    def getJsonMsg(self, msg_list):
        pout = self.params.copy()
        for p in pout:
            if 'type' in p and p['type'] == 'model' and 'api_key' in p:
                del p['api_key']
        resp_json_out = {
            'chat': msg_list,
            'type': self.getType(),
            'params': self.params
        }
        linked = []
        for info in self.by_ext_affected_list:
            linked.append(info.parent.getName())
        resp_json_out['linked'] = linked
        path = self.getParentPath()
        resp_json_out['parent'] = path
        return resp_json_out
    
    def getParentPath(self):
        if self.parent and self.caretaker is None:
            return self.parent.getClearName(self.manager)
        return ""

    
    def removeJsonFile(self):
        os.remove(self.path)

    def saveJsonToFile(self, msg_list):
        resp_json_out = self.getJsonMsg(msg_list)  # Prepare JSON data

        retries = 5
        delay = 1
        temp_filename = ""

        for attempt in range(retries):
            try:
                with tempfile.NamedTemporaryFile(mode="w", dir=os.path.dirname(self.path), delete=False) as temp_file:
                    json.dump(resp_json_out, temp_file, indent=1)
                    temp_filename = temp_file.name

                # Try to acquire the lock (creating the file if it doesn't exist)
                try:
                    # with open(self.path, 'x') as lock_file:  # 'x' mode for exclusive creation
                        os.replace(temp_filename, self.path)
                        # print("Save json to", self.path,"msg[",len(msg_list),"] params[", len(self.params),"]") # Log success
                        break  # Success! Exit retry loop

                # Handle file exists error (likely lock by another process)
                except FileExistsError:  # Specific to 'x' mode usage on Python 3.3+
                    if attempt < retries - 1:
                        time.sleep(delay)
                        logger.warning("Retry %s/%s (file locked)", attempt + 1, retries)  # More informative error message
                    else:
                        raise  # Give up after retries, reraise the last exception


            except OSError as e:  # Handle other OS errors (e.g., permissions)
                # Clean up the temporary file, even on error. Critical
                try:
                    os.remove(temp_filename)
                except FileNotFoundError:
                    logger.debug("Temp file already removed: %s", temp_filename)
                except OSError as e:
                    logger.warning("Failed to remove temp file %s: %s", temp_filename, e)


                if attempt < retries - 1:
                    time.sleep(delay)
                    logger.warning("Retry %s/%s (OSError: %s)", attempt + 1, retries, e)  # More informative error message
                else:
                    raise # Reraise the exception after retries

            except Exception as e:
                # Clean up the temporary file on general errors as well
                try:
                    os.remove(temp_filename)
                except FileNotFoundError:
                    logger.debug("Temp file already removed: %s", temp_filename)
                except OSError as e:
                    logger.warning("Failed to remove temp file %s: %s", temp_filename, e)

                logger.warning("Can't save JSON file: %s", e)
                raise # Reraise exception

    def getJsonFilePath(self):
        return self.path

    def deleteJsonFile(self):
        path = Loader.getUniPath(self.path)
        logger.debug('Remove file %s', path)
        if os.path.exists(path):
            os.remove(path)

        # path = self.path
        # if not os.path.exists(path):
        #     with open(path, 'w') as f:
        #         print('Create file: ', path)

    def saveTxt(self, text):
        with open(self.path, 'w', encoding="utf-8") as f:
            f.write(text)

    def openTxt(self):
        with open(self.path, 'r', encoding="utf-8") as f:
            return f.read()

    def saveRespJson(self, request, response):
        resp_json_out = {}
        resp_json_out['request'] = request
        resp_json_out['responses'] = response
        with open(self.path, 'w') as f:
            json.dump(resp_json_out, f, indent=1)

    def checkFile(self):
        if not os.path.exists(self.path):
            return False
        if os.stat(self.path).st_size == 0:
            return False
        return True

    def processResponse(self):
        request = self.getRichPrompt()
        responses = self.getResponse(request)
        if len(responses) == 0:
            chat = LLModel()
            self.user = chat.getUserTag()
            self.chat = chat.getAssistTag()
            res, text = chat.recvResponse(request)
            if res:
                self.saveRespJson(request, responses)

    def resetResetableParams(self, params):
        # print('Reset param for', self.getName())
        for param in params:
            try:
                param['cur'] = param['str']
            except:
                pass
        return params
    
    def checkLoadCondition(self, msg_trgs, msg_list) -> bool:
        if msg_trgs == msg_list:
            return True
        return False
    
    def getResponseFromFile(self, msg_list, remove_last=True):
        mypath = self.manager.getPath()
        onlyfiles = [f for f in listdir(mypath) if isfile(join(mypath, f))]

        if self.trgtaskname != "":
            targettaskfile = self.trgtaskname + self.manager.getTaskExtention()
            if targettaskfile in onlyfiles:
                targettask_path = FileMan.addFolderToPath(mypath,[targettaskfile])
                rq = Reader.ReadFileMan.readJson(Loader.getUniPath(targettask_path))
                if 'chat' in rq and 'param' in rq:
                    self.path = targettask_path
                    self.setName(self.trgtaskname)
                    self.params = self.resetResetableParams(rq['params'])
                    return rq['chat']

  
        # print("Get response from files:", onlyfiles)
        trg_file = self.filename + self.manager.getTaskExtention()
        # print('Target name:', trg_file)
        # for file in onlyfiles:
        if trg_file in onlyfiles:
            file = trg_file
            if file.startswith(self.getType()):
                path = os.path.join(mypath, file)
                try:
                    # print('Open file by path', path)
                    with open(path, 'r') as f:
                        rq = json.load(f)
                    if 'chat' in rq:
                        msg_trgs = rq['chat'].copy()
                        if remove_last and len(msg_trgs):
                            msg_trgs.pop()
                        stopped = False
                        if 'params' in rq:
                            # print("params=", rq['params'])
                            for param in rq['params']:
                                if 'stopped' in param and param['stopped']:
                                    stopped = True
                        if self.checkLoadCondition(msg_trgs, msg_list) or stopped or self.is_freeze:
                            # print(10*"====", "\nLoaded from file:",path)
                            self.path = path
                            self.setName(file.split('.')[0])
                            if 'params' in rq:
                                self.params = self.resetResetableParams(rq['params'])
                            return rq['chat']
                        else:
                            # print(10*"====", "\nLoaded from file:",path)
                            self.is_freeze = True
                            self.path = path
                            self.setName(file.split('.')[0])
                            if 'params' in rq:
                                self.params = self.resetResetableParams(rq['params'])
                            return rq['chat']
                            # print('No right data in file')
                    else:
                        print('No chat in file')
                except json.JSONDecodeError as e:
                    print('Json error',e)
        return []

    def getResponse(self, request):
        mypath = self.manager.getPath()
        onlyfiles = [f for f in listdir(mypath) if isfile(join(mypath, f))]
        for file in onlyfiles:
            if file.startswith(self.getType()):
                path = mypath + file
        # if os.stat(self.path).st_size != 0:
                try:
                    with open(path, 'r') as f:
                        rq = json.load(f)
                    if 'request' in rq and rq['request'] == request:
                        self.path = path
                        return rq['responses']
                except json.JSONDecodeError:
                    pass
        return []

    def createLinkToTask(self, task) -> TaskDescription:
        out = super().createLinkToTask(task)
        self.saveJsonToFile(self.msg_list)
        return out

    def completeTask(self) -> bool:
        res = super().completeTask()
        # info = TaskDescription(prompt=self.getRichPrompt(),
                            #    prompt_tag=self.getTagPrompt())
        # self.update(info)
        return res

    def getTagPrompt(self):
        return self.prompt_tag
        # return self.msg_list[len(self.msg_list) - 1]["role"]

    def useLinksToTask(self, stepped = False):
        # print(self.getName(), 'update link to', [t.getName() for t in self.getAffectedTasks()])
        if len(self.msg_list) == 0:
            return
        text = self.msg_list[len(self.msg_list) - 1].get("content","")
        text = self.findKeyParam(text)
        eres, eparam = self.getParamStruct("emitter", True)
        if eres:
            old_hash = eparam.get("hash","")
            cur_hash = Txt.compute_sha256_hash(text)
            if eparam.get("emit_reason","hash") == "hash" and old_hash != cur_hash:
                eparam["hash"] = cur_hash
                self.setParamStruct( eparam )
            elif eparam.get("emit_reason","hash") == "hash" and old_hash == cur_hash:
                self.updateUpdationInfo(f"Block emitting cz of hash")
                return
        for task in self.affect_to_ext_list:
            input = task
            input.prompt = text
            input.enabled = not self.is_freeze
            input.parent = self
            input.stepped = stepped
            input.params = self.copyAllParamsConv()
            self.updateUpdationInfo(f"transmit from {self.getName()} to {task.target.getName()}")
            # print(self.getName(),'[ frozen=', self.is_freeze,'] linked to')
            task.method(input)

    def affectedTaskCallback(self, input: TaskDescription):
        pass
        # print("My name is ", self.getName())
        # print("My prompt now is ", self.getRichPrompt())
        # print("Msgs=",pprint.pformat(self.msg_list))

    def beforeRemove(self):
        super().beforeRemove()
        self.deleteJsonFile()

    def whenParentRemoved(self):
        super().whenParentRemoved()
        if len(self.msg_list) > 0:
            last = self.msg_list.pop()
            self.msg_list = []
            self.msg_list.append(last)
        self.saveJsonToFile(self.msg_list)

    def getMsgInfo(self):
        if len(self.msg_list):
            out = self.msg_list[len(self.msg_list) - 1]
            return "", out["role"],out["content"]
        return super().getMsgInfo()

    def preUpdate(self, input: TaskDescription = None):
        if input:
            self.prompt = input.prompt
            self.prompt_tag = input.prompt_tag
            for param in input.params:
                self.updateParam(param["name"], param["value"])

            self.saveJsonToFile(self.msg_list)

    def stdProcessUnFreeze(self, input=None):
        # res, pparam = self.getParamStruct('block')
        if self.checkBlock():
            self.is_freeze = True
            return

        if self.parent:
            self.is_freeze = self.parent.is_freeze

        # res, is_input = self.getParam("input")
        # Инпут изначально планировался как средство остановки обновления до ожидания действий пользователя, теперь его "заменяет" блокировка, может быть он теперь и не нужен?
        res = False

        if res and is_input:
            if input and input.manual:
                self.is_freeze = False
            else:
                self.is_freeze = True
        else:
            if self.parent == None:
                self.is_freeze = False

    def checkInput(self, input: TaskDescription = None):
        # print('Check input')
        if input:
            self.prompt = input.prompt
            self.prompt_tag = input.prompt_tag
            # print('Params:', input.params)
            for param in input.params:
                if 'name' in param and 'value' in param and 'prompt' in param:
                    self.updateParam(param["name"], param["value"],param["prompt"])
            
            if input.parent:
                # self.parent = input.parent
                # self.parent.addChild(self)
                self.setParent(input.parent)
                # print("New parent=", self.parent)

            self.saveJsonToFile(self.msg_list)

    def getBranchedName(self) -> str:
        index = 0
        trg = self
        names = self.getName() + "_"
        while(index < 1000):
            par = trg.parent
            if par == None:
                break
            # print("type=",par.getType())
            if par.checkType("Iteration"):
                pname = par.getName().replace("Iteration","It")
                res, i = par.getParam("index")
                print("it_res_i",res,i)
                if res:
                    names += pname + "_" + i + "_"
            elif par.checkType("IterationEnd"):
                if par.iter_start:
                    trg = par.iter_start.parent
            else:
                pass
            trg = par
            index += 1
        return names
    
    def getTasksContent(self, except_task = []):
        task = self
        index = 0
        out = []
        while(index < 1000):
            res, msg, par = task.checkGetContentAndParent()
            if res and task.getName() not in except_task:
                msg.extend(out)
                out = msg
            if par is None:
                break
            else:
                task = par
            index += 1
        return out


    def checkGetContentAndParent(self) -> list[bool, list, BaseTask]:
        res, pparam = self.getParamStruct('hidden')
        if res and pparam['hidden']:
            return False, [], self.parent
        val = [rd.getPackForRecord(self.getLastMsgRole(), self.findKeyParam(self.getLastMsgContent()), self.getName())]
        if self.parent != None:
            self.parent.setActiveBranch(self)
        return True, val, self.parent
    
    def iterrateArrayForced( self ):
        ares, aparam = self.getParamStruct(param_name='array', only_current=True)
        if ares:
            naparam = ar.iterateOverArrayFromParam(self, aparam)
            self.updateParam2(naparam)

    def resetCommandGenerator( self ):
        res, param = self.getParamStruct(param_name='cmd_generator', only_current=True)
        if res:
            param["hash"] = ""
            self.setParamStruct( param )


    def generateCommandFromTask( self ):
        if self.isFrozen():
            return
        res, param = self.getParamStruct(param_name='cmd_generator', only_current=True)
        if res and param.get("active", True):
            cmd_text = self.findKeyParam(param.get("content",""))
            prev_hash = param.get("hash","")
            cmd_hash = Txt.compute_sha256_hash( cmd_text )
            if cmd_hash == prev_hash:
                return
            jres, cmd = Loader.loadJsonFromText( cmd_text )
            if jres:
                if isinstance( cmd, dict ):
                    self.updateUpdationInfo("Act dict")
                    if "action" in cmd:
                        self.updateAutoCommand2param( cmd )
                        param["hash"] = cmd_hash
                        self.setParamStruct( param )
                    else:
                        print("No action in dict")
                elif isinstance( cmd, list ):
                    self.updateUpdationInfo("Act list")
                    one_action = False
                    for action in cmd:
                        if "action" in action:
                            action_name = action["action"]
                            self.updateUpdationInfo(f"Add action {action_name}")
                            self.updateAutoCommand2param( action )
                            one_action = True
                        else:
                            self.updateUpdationInfo(f"Action error:\n{action}")
                    if one_action:
                        param["hash"] = cmd_hash
                        self.setParamStruct( param )
                    else:
                        self.updateUpdationInfo(f"No action found in act list:\n{cmd}")
            else:
                self.updateUpdationInfo(f"Error on json convertion")


    def internalUpdateParams(self):
        self.updateRecordedParam()
        self.setParamStruct({'type':'branch','code':self.getBranchCodeTag()})
        res, param = self.getParamStruct(param_name='records', only_current=True)
        if res:
            rres, rparam = rd.appendDataForRecord(param, self.getTasksContent())
            if rres:
                self.setParamStruct(rparam)
        ares, aparam = self.getParamStruct(param_name='array', only_current=True)
        if ares:
            if "idx" in aparam:
                start_index = aparam["idx"]
            naparam = ar.checkArrayIteration(self, aparam)
            if naparam.get("freeze_if_array_end", False) and "len" in naparam and "idx" in naparam and naparam["idx"] >= naparam["len"] -1 and naparam["idx"] == start_index:
                self.freezeTask()
            self.updateParam2(naparam)
            self.updateUpdationInfo(f"Array report: {aparam.get("report","")}")

        self.generateCommandFromTask()

        fres, fparam = self.getParamStruct("format",True)
        if fres:
            tres, trg = Loader.loadJsonFromText( self.findKeyParam( fparam.get("target","")))
            fconvert = fparam.get("convert_type","tomd")
            if fconvert == "tomd":
                ores, options = Loader.loadJsonFromText( self.findKeyParam( fparam.get("description","") ) )
                if ores and tres and isinstance( trg, dict ):
                    fparam["result"] = Txt.convertJsonDictToText2(trg, options)
                    self.setParamStruct(fparam)
                elif ores and tres and isinstance( trg, list ):
                    res_text = ""
                    for value in trg:
                        res_text += Txt.convertJsonDictToText2( value , options)
                    fparam["result"] = res_text
                    self.setParamStruct(fparam)
                else:
                    self.updateUpdationInfo(f"Error on jsondict to text convert")
            elif fconvert == "tomd_jinja2":
                format_report = Txt.jsonTextToMarkdown(self.findKeyParam( fparam.get("target","")),self.findKeyParam( fparam.get("jinja2_template","")))
                self.updateUpdationInfo(format_report["report"])
                fparam["result"] = format_report["output"]
                self.setParamStruct(fparam)
            elif fconvert == "trgkey":
                ftrgkey = Txt.convertCommaSeparatedToList( fparam.get("keyspath",""))
                if len( ftrgkey ):
                    target_json = trg
                    for key in ftrgkey:
                        if key in target_json:
                            target_json = target_json[key]
                            if not isinstance(target_json, dict):
                                break
                        else:
                            self.updateUpdationInfo(f"Can't find {key} in {target_json}")
                            break
                    foutput = fparam.get("output","json")
                    if foutput == "json":
                        fparam["result"] = Loader.convJsonToText(target_json)         
                    elif foutput == "list":
                        if isinstance( target_json, list) and len(target_json) and isinstance(target_json[0], str):
                            text = "\n".join(["- " + t for t in target_json])
                            fparam["result"] = text
                        else:
                            fparam["result"] = Loader.convJsonToText(target_json)         
                    elif foutput == "str":
                        if isinstance(target_json, str):
                            fparam["result"] = target_json
                        else:
                            fparam["result"] = Loader.convJsonToText(target_json)         
                else:
                    self.updateUpdationInfo(f"Error on jsondict to text convert ({ fconvert })")

        jres, jparam = self.getParamStructConverted("json_filter", True)
        if jres:
            logger.debug("Update json filter with\n%s", jparam)
            self.updateParamStruct("json_filter", "result", Jtasktool.filterUsingParameters( jparam ))
        self.getProposalsFromTask()
        self.addTextWithInfoCommands()
        self.getTargetToolFromOutput()
        self.updateGeneratedAction()
        self.updateAutoCommand()
        self.autoExecuteTaskByParam()
        self.saveUpdationInfo()
        self.resetUpdationInfo()


    def getTargetToolFromOutput( self ):
        gres, gparam = self.getParamStruct("get_tool_output", True)
        if gres:
            trg_tool_name = self.findKeyParam( gparam.get("tool_name","") )
            trg_body = self.findKeyParam(gparam.get("target",""))
            res_opt = self.findKeyParam( gparam.get("res_opt", "first") )
            freeze_on_fail = gparam.get("freeze_on_fail", False)
            success_fun_search = False
            jres, jobj, jreport = Loader.loadJsonFromTextStr(trg_body)
            gparam["result"] = ""
            if jres:
                if isinstance(jobj, list) and len(jobj) > 0:
                    if res_opt == "first":
                        self.updateUpdationInfo("Search first appearence ...")
                        result = None
                        for tool in jobj:
                            if "function" in tool and "name" in tool["function"]:
                                name = tool["function"]["name"]
                                self.updateUpdationInfo(f"Found `{name}`")
                                if trg_tool_name == "" and "arguments" in tool["function"]:
                                    result = tool["function"]["arguments"]
                                    break
                                elif name == trg_tool_name:
                                    if "arguments" in tool["function"]:
                                        args = tool["function"]["arguments"]
                                        if isinstance( args, dict):
                                            result = {"gs_actionname":trg_tool_name}
                                            result.update( args )
                                        break
                                    elif "arguments" not in tool["function"]:
                                        self.updateUpdationInfo(f"No args")
                        if result != None:
                            gparam["result"] = Loader.convJsonToText(result)
                            success_fun_search = True
                        else:
                            self.updateUpdationInfo(f"No `{trg_tool_name}` in target")
                else:
                    self.updateUpdationInfo(f"getTargetToolFromOutput error: not list")
            else:
                self.updateUpdationInfo(f"getTargetToolFromOutput error: {jreport}")
            self.setParamStruct( gparam )
            if freeze_on_fail and not success_fun_search:
                self.freezeTask()

    def resolveField( self ):
        ares, aparam = self.getParamStruct("resolve_field", True)
        report_resolve_field = []
        if ares:
            report_resolve_field.append("Resolve field parameter:")
            input_data = self.findKeyParam( aparam.get("input_data","[[current:msg_content]]") )
            base_dict_str = self.findKeyParam( aparam.get("trg_dict","") )
            jres, jobj, jreport = Loader.loadJsonFromTextStr(base_dict_str)
            if jres:
                if input_data in jobj:
                    aparam["result"] = Loader.convJsonToText( jobj[input_data] )
                    report_resolve_field.append("Result ready")
                else:
                    report_resolve_field.append(f"No field for {input_data}")
            else:
                report_resolve_field.append(f"No target dictionary available:\n{jreport}")


        if ares:
            aparam["report"] = "\n".join(report_resolve_field)
            self.setParamStruct(aparam)



    def autoExecuteTaskByParam( self ):
        ares, aparam = self.getParamStruct("execute_commands", True)
        report_exe_cmd = []
        if ares and aparam.get("active",True):
            name = self.findKeyParam( aparam.get("target_task","") )
            cmds_text = self.findKeyParam(aparam.get("cmds","[]"))
            reason = aparam.get("reason","hash")
            exe_on = False
            if reason == "hash":
                cmds_old_hash = aparam.get("hash","")
                cmds_hash = Txt.compute_sha256_hash( cmds_text)
                if cmds_old_hash != cmds_hash:
                    exe_on = True
            elif reason == "manual_off":
                pass
            elif reason == "manual_on":
                exe_on = True
                aparam["reason"] = "manual_off"
            if exe_on:
                report_exe_cmd.append("Execute commands")
                res, cmds = Loader.loadJsonFromText(cmds_text)
                if res and isinstance(cmds, list) and self.manager != None:
                    task : BaseTask = self.manager.getTaskByAnyName(name)
                    if task != None:
                        task.preExeCmds( aparam )
                        result = task.exeExTreeTaskCmds(cmds)
                        aparam["hash"] = cmds_hash
                        report_exe_cmd.append( f"Run [{name}] cmds:{result}")
                    else:
                        report_exe_cmd.append(f"No task with [{name}] name")
                else:
                    report_exe_cmd.append(f"Can not understand json:{cmds_text} or invalid manager")
            else:
                report_exe_cmd.append("Do not exe cz hash")
        elif ares and not aparam.get("active",False):
            name = self.findKeyParam( aparam.get("target_task","") )
            cmds_text = self.findKeyParam(aparam.get("cmds","[]"))
            task : BaseTask = self.manager.getTaskByAnyName(name)
            exist = "not exist" if task == None else "exist"
            report_exe_cmd.append(f"Available commands for [{name}] ({exist}):\n{cmds_text}")
        if ares:
            aparam["report"] = "\n".join(report_exe_cmd)
            self.setParamStruct(aparam)


    def setRecordsParam(self):
        print('Set',self.getName(),'to recording')
        self.setParamStruct(rd.createRecordParam(self.getTasksContent()))

    def clearRecordParam(self):
        pass
        # res, param = self.getParamStruct(param_name='records', only_current=True)
        # if res:
        #     np = rd.clearRecordData(param)
        #     self.setParamStruct(np)

    def forceResetArray(self):
        res, param = self.getParamStruct('array', only_current=True)
        if res:
            self.updateUpdationInfo(f"{self.getName()}: reset array param" )
            param = ar.resetArrayParam(self, param)
            self.updateParam2( param )
        return super().forceResetArray()
    
    def forceResetHash(self):
        res, param = self.getParamStruct('check', only_current=True)
        if res:
            self.updateUpdationInfo(f"{self.getName()}: reset hash" )
            self.updateParamStruct('check','hash','')
        return super().forceResetHash()

    def forceResetEmitter(self):
        res, param = self.getParamStruct('emitter', only_current=True)
        if res:
            self.updateUpdationInfo(f"{self.getName()}: reset hash for emitter" )
            self.updateParamStruct('emitter','hash','')
        return super().forceResetHash()
    
    def cleanHashParamData ( self, param_name ):
        res, param = self.getParamStruct(param_name, only_current=True)
        if res:
            self.updateUpdationInfo(f"{self.getName()}: reset hash for {param_name}" )
            self.updateParamStruct(param_name,'hash','')
        return super().forceResetHash()
 

    def forceCleanChat(self):
        self.forceResetArray()
        self.forceResetHash()
        self.forceResetEmitter()
        self.resetCommandGenerator()
        self.clearAutoCommand2param()
        self.cleanHashParamData( "execute_commands" )
        self.saveAllParams()
        return super().forceCleanChat()

    def getChatRecords(self) ->list:
        res, param = self.getParamStruct(param_name='records', only_current=True)
        if res:
            return rd.getDataFromRecordParam(param)
        return []


    def update(self, input: TaskDescription = None):
        self.updateUpdationInfo(f"Start update")
        self.checkInput(input)
        if not input.update_on:
            return "","",""
        out = super().update(input)
        self.internalUpdateParams()
        # for child in self.getChilds():
            # child.freezeTask()
        return out

    def getInfo(self, short=True) -> str:
        if len(self.msg_list) > 0:
            sprompt = self.msg_list[-1]['content']
        else:
            sprompt = self.prompt
        if short and len(sprompt) > 20:
            return sprompt[0:20] + "..."
        else:
            return sprompt
        
    def updateParam2(self, param_vals : dict):
        if 'type' in param_vals:
            param_name = param_vals['type']
        else:
            return
        logger.debug(" updateParam2 %s", self.getName())
        for param in self.params:
            if 'type' in param and param['type'] == param_name:
                param.update(param_vals)
                return
        if param_vals['type'] == 'array':
            res, np = ar.saveArrayToParams(self,param_vals)
            if res:
                param_vals = np
        self.params.append(param_vals)


    def updateParam(self, param_name, data, add_param = None):
            found = False
            # print(add_param)
            for param in self.params:
                if param_name in param:
                    param[param_name] = data
                    if add_param is not None:
                        param.update(add_param)
                    found = True
            if not found:
                param_new = {"type": param_name, param_name: data}
                if add_param is not None:
                    param_new.update(add_param)
                self.params.append(param_new)

    def getParamFromExtTask(self, param_name):
        return False, self.parent, None

    def getParamStructFromExtTask(self, param_name):
        return False, self.parent, None
     
    def updateParamStruct(self, param_name, key,val):
        # print('Update', param_name, key, 'with', val,'for', self.getName())
        # if isinstance(val,str):
        #     print('get str')
        # elif isinstance(val,list):
        #     print('get list')
        # else:
        #     print('not str and not list')
        if param_name.startswith('child'):
            name = param_name.split(':')[1]
            for param in self.params:
                if "type" in param and param["type"] == 'child' and param['name'] == name:
                    param[key] = val
        else:
            for param in self.params:
                if "type" in param and param["type"] == param_name:
                    if key in param:
                        if param_name == 'array' and key == 'parse':
                            param[key] = val
                            nparam = ar.updateArrayParam(self, param)
                            param.update(nparam)
                        elif isinstance(val, str) and isinstance(param[key], list):
                            success = True
                            try:
                                value = ast.literal_eval(val)
                                success = True
                            except:
                                success = False
                            try:
                                value = json.loads(val)
                                success = True
                            except:
                                success = False
                            if success:
                                param[key] = value
                        else:
                            param[key] = val
                    else:
                        param[key] = val

        # print('Res params=',self.params)
        self.saveJsonToFile(self.msg_list)

    def getCurParamStructValue(self, param_name, key):
        return self.getParamValueByKey(self.params, param_name, key)
   
    def getParamStructByKey(self, params : list, param_name : str):
        for param in params:
            if "type" in param and param["type"] == param_name:
                return True, param 
        return False, {}

    def getParamValueByKey(self, params : list, param_name : str, key : str):
        for param in params:
            if "type" in param and param["type"] == param_name:
                if key in param:
                    return True, param[key]
        return False, ''

    def setParamStruct(self, param : dict):
        logger.debug("setParamStruct %s", self.getName())
        self.updateParam2(param.copy())
        # print('Init params=',self.params)
        # if 'type' in param:
            # self.params.append(param)
        if self.msg_list:
            self.saveJsonToFile(self.msg_list)

    def rmParamStructByName(self, param_name):
        trg = None
        for param in self.params:
            if 'type' in param and param['type'] == param_name:
                logger.debug('Remove |%s| param from %s ', param['type'], self.getName())
                # print('Remove', param['type'],'from', self.getName())
                trg = param
        if trg != None:
            self.params.remove(trg)
            self.saveJsonToFile(self.msg_list)

    def rewriteParamStruct(self, trg_param: dict):
        if 'type' in trg_param:
            param_name = trg_param['type']
        else:
            return False
        for param in self.params:
            if 'type' in param and param['type'] == param_name:
                self.updateUpdationInfo(f"Rewrite{param_name}from {self.getName()}")
                for k, v in trg_param.items():
                    if k != 'type':
                        self.updateUpdationInfo(f"Update {k} with {v}")
                        param[k] = v
                return True
        return False



    def rmParamStruct(self, param):
        try:
            self.params.remove(param)
            self.saveJsonToFile(self.msg_list)
        except Exception as e:
            print('Error on remove param:',e)
    
    def getParamStructChoices(self, param_name, param_key):
        pres, pparam = self.getParamStruct(param_name, True)
        if pres and param_key in pparam:
            value = Loader.convJsonToText(pparam[param_key])
            return value, [value,""]
        return super().getParamStructChoices(param_name, param_key)

    def getParamStruct(self, param_name, only_current = False):
        if not isinstance(param_name, str):
            return False, None
        # print('Get in param', param_name, 'struct')
        forbidden_names = finder.getExtTaskSpecialKeys()
        if param_name not in forbidden_names and not only_current:
            parent_task = self.parent
            index = 0
            while(index < 1000):
                if parent_task is None:
                    break
                curr_partask = parent_task
                res, parent_task, val = parent_task.getParamStructFromExtTask(param_name)
                if res:
                    cparam = copy.deepcopy(val)
                    val = curr_partask.convParamStruct(cparam)
                    return True, val
        # print('Search in self params')
        if param_name.startswith('child'):
            name = param_name.split(':')[1]
            for param in self.params:
                if "type" in param and param["type"] == 'child' and param['name'] == name:
                    return True, param
        for param in self.params:
            if "type" in param and param["type"] == param_name:
                return True, param
        return False, None

    def getParamNames( self, prefix):
        out = []
        for param in self.params:
            if "type" in param:
                if param["type"].startswith(prefix):
                    out.append( param["type"] )
        return sorted( out )

 
    
    def getParamList(self):
        forbidden_names = finder.getExtTaskSpecialKeys()
        out = []
        for p in self.params:
            if 'type' in p:
                if p['type'] not in forbidden_names:
                    out.append(p)
        return out
    
    def setParam(self, param):
        print("Set param:", param)
        if isinstance(param, str):
            self.params = json.loads(param)
        elif isinstance(param, list):
            self.params = param
        else:
            return
        self.syncParamToQueue()
        self.saveJsonToFile(self.msg_list)

    def getParam(self, param_name):
        forbidden_names = finder.getExtTaskSpecialKeys()
        if param_name not in forbidden_names:
            parent_task = self.parent

            index = 0
            while(index < 1000):
                if parent_task is None:
                    break
                res, parent_task, val = parent_task.getParamFromExtTask(param_name)
                if res:
                    return True, val
        # если ничего не нашли загружаем стандартное
        # print("Params=",self.params)
        for param in self.params:
            for k,p in param.items():
                # print("k=",k,"p=",p)
                if param_name == k:
                    return True, p
                
        
        res, default_value =  self.reqhelper.getValue(self.getType(), param_name)
        if res:
            return True, default_value
        # print("Found nothing for", param_name)
        return False, None
    
    def findKeyParam(self, text: str)->str:
        manager = self.manager
        base = self
        idx = 0
        if not isinstance( text, str):
            return str(text)
        #  print(f"Task: {self.getName()}")
        while idx < 10000:
             n_text, task, ress, repeat = finder.findByKey2(text, manager, base)
             idx +=1
            #  print(f"Conditions: t=b: {task == base} r: {ress}")
             if repeat:
                 text = n_text
             elif task == base:
                 break
             elif ress == 0:
                 break
             else:
                 base = task
                 manager = base.manager
                 text = n_text
        return n_text
    
    def checkParameterForCopyAllParams( self, param : dict ):
        return False
    
    def copyAllParamsAndCheckType( self, copy_info = False, convertions_list : list[dict] = [] ):
        params = self.copyAllParams( copy_info= copy_info )
        for conv in convertions_list:
            if self.checkType(conv.get("src", "")):
                to_del = []
                for p in params:
                    if self.checkParameterForCopyAllParams( p ):
                        to_del.append(p)
                for p in to_del:
                    params.remove(p) 
        return params
    
    def copyAllParams(self, copy_info = False) -> list[dict]:
        pparams = self.getAllParams()
        to_del = []
        for p in pparams:
            if 'type' in p and p['type'] == 'task_creation':
                to_del.append(p)
            if 'type' in p and p['type'] == 'child':
                to_del.append(p)
            if 'type' in p and p['type'] == 'link':
                to_del.append(p)
            if 'type' in p and p['type'] == 'copied':
                to_del.append(p)
            if 'type' in p and p['type'] == 'branch':
                to_del.append(p)
            if 'type' in p and p['type'] == 'onupdate_result':
                to_del.append(p)
            # if 'type' in p and p['type'] == 'bud':
            #     to_del.append(p)
        for p in to_del:
            pparams.remove(p)

        if copy_info:
            found = False
            for p in pparams:
                if 'type' in p and p['type'] == 'copied':
                    found = True
                    p['cp_path'].append(self.getName())
                    break
            if not found:
                pparams.append({'type':'copied','cp_path':[self.getName()]})

        return pparams
    
    def copyAllParamsConv(self):
        params = self.copyAllParams()
        outputs = []
        for param in params:
            conv_param = {}
            for key, value in param.items():
                if isinstance(value, str):
                    converted = self.findKeyParam(value)
                    conv_param.update({key: converted})
                else:
                    conv_param.update({key: value})
            outputs.append( conv_param )
        return outputs
    
    
    def getParamStructConverted(self, param_name, only_current = False):
        res, param = self.getParamStruct( param_name, only_current )
        if res:
            param = self.convParamStruct(copy.deepcopy(param))
            return res, param
        return res, copy.deepcopy(param)

    def convParamStruct(self, param :dict):
        for key, value in param.items():
            if isinstance(value, str):
                param[key] = self.findKeyParam(value)
        return param

        

    def getAllParams(self):
        pparams = copy.deepcopy(self.params)
        return pparams
    
    def afterRestoration(self):
        self.saveJsonToFile(self.msg_list)

    def setBranchSummary(self, summary : str):
        logger.debug('Set branch summary: %s', summary)
        pars = self.getAllParents()
        param = {'type':'summary','text': summary}
        pars[0].setParamStruct(param)
        

    def getBranchSummary(self) -> str:
        pars = self.getAllParents()
        res, param = pars[0].getParamStruct('summary')
        if res:
            return param['text']
        return pars[0].getName()
    
    def getWordTokenPairs(self):
        content = self.findKeyParam(self.getLastMsgContent())
        res, param = self.getParamStruct('model')
        output = []
        if res:
            chat = LLModel(param)
            words = content.split(" ")
            for word in words:
                msg = word
                tokens = chat.getTokensFromMessage(msg)
                output.append({"token": msg, "bytes": tokens})
        return output

    def getAutoCommand(self):
        tres, tparam = self.getParamStruct("autocommander", only_current=True)
        if tres:
            ares, actions, tparam = Actions.getActionsFromPack(tparam)
            if ares:
                self.setParamStruct( tparam )     
            return ares, actions  
        return super().getAutoCommand()
    
    def checkDictBuffer ( self ):
        dres, dparam = self.getParamStruct("dictbuffer", only_current=True)
        if dres and 'status' in dparam and dparam['status'] == "Ready":
            return True
        elif dres and 'status' in dparam and dparam['status'] == "Done":
            return False
        elif dres:
            return True
        return False
        
    
    def clearDictBuffer( self):
        dres, dparam = self.getParamStruct("dictbuffer", only_current=True)
        if dres:
            dparam['status'] = "Done"
            self.setParamStruct(dparam)

    

    def saveDictBuffer( self, cmd : dict):
        dres, dparam = self.getParamStruct("dictbuffer", only_current=True)
        if dres and 'status' in dparam and dparam['status'] == "Done":
            pass
        elif dres:
            jres, jobj = Loader.loadJsonFromText( dparam["buffer"] )
            if jres:
                jobj.append( cmd)
                dparam['buffer'] = Loader.convJsonToText( jobj )
                dparam['status'] = "Ready"
                self.setParamStruct(dparam)
                return
            else:
                return
        dparam = {
            "type":"dictbuffer",
            "buffer": Loader.convJsonToText([cmd]),
            "status": "Ready"
            }
        self.setParamStruct(dparam)

    def removeAutoCommandFromparam( self, cmd : dict):
        if "action" in cmd:
            tres, tparam = self.getParamStruct("autoactioner", only_current=True)
            if tres:
                if 'cmds' in tparam and isinstance(tparam['cmds'], list):
                    trg = cmd.get("aa_time","")
                    if trg == "":
                        return
                    trg_act = None
                    for action in tparam['cmds']:
                        time = action.get("aa_time","")
                        if trg == time:
                            trg_act = action
                            break
                    if trg_act != None:
                        print("Remove:", trg_act)
                        tparam['cmds'].remove(trg_act)
                        self.setParamStruct(tparam)

                # content = self.findKeyParam(tparam['input'])
                # jres, jobj = Loader.loadJsonFromText( content )
                # if jres:
                #     try:
                #         jobj.remove( cmd)
                #         tparam['input'] = Loader.convJsonToText( jobj )
                #         self.setParamStruct(tparam)
                #     except Exception as e:
                #         pass

    def updateAutoActCmdInput ( self, tparam ):
        if 'input' not in tparam:
            return
        content = self.findKeyParam(tparam['input'])
        jres, jobj = Loader.loadJsonFromText( content )
        if jres:
            tparam["input"] = Loader.convJsonToText( jobj )
            tparam["cmds"] = []
            timeinfo = self.getTimeInfo()
            for idx, ncmd in enumerate(jobj):
                print(f"Add {idx}")
                ncmd["aa_idx"] = idx
                ncmd["aa_time"] = timeinfo
                tparam["cmds"].append(ncmd)
        # else:
            # print("Not dict")

    def addTextWithInfoCommands( self ):
        ares, aparam = self.getParamStruct("addinfo_commands", True)
        if ares:
            name = self.findKeyParam( aparam.get("target_task","") )
            task : BaseTask = self.manager.getTaskByAnyName(name)
            cmds_text = self.findKeyParam(aparam.get("cmds","[]"))
            cmds_label = self.findKeyParam(aparam.get("key","cmds"))
            jres, cmds, jreport = Loader.loadJsonFromTextStr(cmds_text)
            if task == None:
                self.updateUpdationInfo(f"No task with {name}")
            elif not jres:
                self.updateUpdationInfo(f"Error on json:{jreport}")
            elif task != None and jres:
                addres, adddata, addreport = task.addInfoForGenslidesCommand( cmds )
                if addres:
                    self.updateUpdationInfo(f"Add info report:{addreport}")
                else:
                    self.updateUpdationInfo(f"Error on add info:{addreport}")
                out = Loader.convJsonToText(
                    {
                        "cmds": adddata
                    }
                )
                aparam["result"] = out
                self.setParamStruct( aparam )


    def updateAutoCommand2param( self, cmd : dict):
        if "action" in cmd:

            cmd2 = copy.deepcopy( cmd )

            cmd2, report = CommandTool.addSupportInformation( cmd2, self.manager)
            self.updateUpdationInfo( report )

            cmd2["aa_idx"] = 0
            cmd2["aa_time"] = self.getTimeInfo()

            tres, tparam = self.getParamStruct("autoactioner", only_current=True)
            if tres:
                if "cmds" in tparam:
                    cmd_name = cmd2["action"]
                    # self.updateUpdationInfo(f"add cmd {cmd_name}")
                    if isinstance(tparam["cmds"], list):
                        cmd["aa_idx"] = len(tparam["cmds"])
                        tparam["cmds"].append( cmd2 )
                    else:
                        tparam["cmds"] = [ cmd2 ]

                    self.setParamStruct(tparam)
                    return
                else:
                    self.updateUpdationInfo("Create new cmds field")
                    content = self.findKeyParam(tparam['input'])
                    jres, jobj = Loader.loadJsonFromText( content )
                    if jres:
                        jobj.append( cmd)
                        tparam["input"] = Loader.convJsonToText( jobj )
                        tparam["cmds"] = []
                        timeinfo = self.getTimeInfo()
                        for idx,ncmd in enumerate(jobj):
                            ncmd["aa_idx"] = idx
                            ncmd["aa_time"] = timeinfo
                            tparam["cmds"].append(ncmd)

                        self.setParamStruct(tparam)
                        return
                    else:
                        self.updateUpdationInfo("No correct json")
                        # print("No correct json")
                    # return
            else:
                pass
                # print("No param")
            tparam = {
            "type":"autoactioner",
            "input": Loader.convJsonToText([cmd]),
            "hash": "",
            "cmds":[cmd2]
            }
            self.setParamStruct(tparam)
        else:
            print("No action")

    def clearAutoCommand2param(self):
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        if tres:
            tparam['input'] = "" 
            tparam['cmds'] = []
            self.setParamStruct(tparam)
        return super().clearAutoCommand2param()       


    def setStatusAutoActCmd ( self, cmds : list, status = "accepted"):
        ares, aparam = self.getParamStruct("userchoices", only_current=True)
        if ares:
            if status in aparam and isinstance(aparam[status], list):
                pass
            else:
                aparam[status] = []
        else:
            aparam = {"type":"userchoices","accepted":[], "declined":[], "needreview":[]}
        for trg in cmds:
            trg["uc_time"] = self.getTimeInfo()
            aparam[status].append(trg)
        self.setParamStruct(aparam)

    def removeAutoActCmdByIndex(self, aa_idxs : list[int]):
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        if tres and "cmds" in tparam and isinstance(tparam["cmds"], list):
            to_rem = []
            for cmd in tparam["cmds"]:
                if cmd["aa_idx"] in aa_idxs:
                    to_rem.append(cmd)
            for cmd in to_rem:
                tparam["cmds"].remove(cmd)
            self.setParamStruct(tparam)
 
    def removeAutoActCmd( self, cmds : list, trg ):
        cmds.remove(trg)
        for idx, cmd in enumerate(cmds):
            cmd["aa_idx"] = idx


    def setAutoActCmdStatus( self, aa_idx : int, aa_status : int ):
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        if tres and "cmds" in tparam and isinstance(tparam["cmds"], list):
            for cmd in tparam["cmds"]:
                if cmd["aa_idx"] == aa_idx:
                    cmd["aa_status"] = aa_status
            self.setParamStruct(tparam)

    def getAutoActCmdByStatus ( self, aa_status : int, remove = False ) -> list[dict]:
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        out = []
        if tres and "cmds" in tparam and isinstance(tparam["cmds"], list):
            for cmd in tparam["cmds"]:
                if "aa_status" in cmd and cmd["aa_status"] > aa_status:
                    out.append( cmd )
        if remove:
            for cmd in out:
                tparam["cmds"].remove(cmd)
            self.setParamStruct(tparam)
            
        return out
 
    def getAutoActCmdAndSetStatus( self, aa_idx : int, status = "accepted"):
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        found = None
        if tres and "cmds" in tparam and isinstance(tparam["cmds"], list):
            for cmd in tparam["cmds"]:
                if cmd["aa_idx"] == aa_idx:
                    found = cmd
                    break
        if found:
            self.setStatusAutoActCmd([cmd], status)
            self.removeAutoActCmd( tparam["cmds"], cmd )
            self.setParamStruct(tparam)
            return cmd
        return None

    def checkAutoActCmds(self):
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        return tres
    
    def getAutoActCmds(self, checkhash = True):
        # print("Get Auto Command2")
        tres, tparam = self.getParamStruct("autoactioner", only_current=True)
        if tres:
            # print(f"Get commands for auto actioner")
            exe_type = tparam.get("exe_type","all")
            # content = self.findKeyParam(tparam['input'])
            # hash = Txt.compute_sha256_hash( content )
            if exe_type == "all":
                if "cmds" not in tparam:
                    self.updateAutoActCmdInput( tparam )
                    self.setParamStruct(tparam)
                if "cmds" in tparam:
                    outcmd = []
                    for trg in tparam["cmds"]:
                        # del outcmd["aa_idx"]
                        # del outcmd["aa_time"]
                        outcmd.append( trg )
                    if checkhash:
                        self.setStatusAutoActCmd(tparam["cmds"],"accepted")
                        tparam["cmds"] = []
                        self.setParamStruct(tparam)
                    return True, outcmd
            # elif exe_type == "single":
            #     cres, cmds = Loader.loadJsonFromText(content)
            #     if cres and isinstance(cmds, list):
            #         if hash != tparam.get('hash',''):
            #             tparam['len'] = len(cmds)
            #             tparam['idx'] = 0
            #             tparam['hash'] = hash
            #         elif tparam['len'] < tparam['idx'] + 1:
            #             return super().getAutoCommand()
            #         idx = tparam['idx']
            #         tparam['idx'] += 1
            #         self.setParamStruct(tparam)
            #         return True, Loader.convJsonToText([cmds[idx]])
            else:
                pass
                # print("Unknown exe type")
        else:
            pass
            # print("No params for autocommand")
        return super().getAutoCommand()
    
    def setAutoCommand(self, type_name, actions: list):
        pass

    def updateAutoCommand(self):

        tres, tparam = self.getParamStruct("autocommander", only_current=True)
        if tres:
            input_value = self.findKeyParam(tparam['input'])
            try:
                tparam = Actions.updateActionsInPack(tparam, input_value)
            except json.JSONDecodeError as e:
                print(f"Error loading JSON: {e}")
            except Exception as e:
                print("Auto command add error:", e)
                tparam = Actions.createEmptyActionsPack() 
                pass
            self.setParamStruct( tparam ) 

    def setUserConsentForBlockChange( self, consent : bool ):
        bres, bparam = self.getParamStruct('block',only_current=True)
        if bres:
            bparam["user_ctrl"] = True
            bparam["user_consent"] = consent
            self.setParamStruct( bparam )

    def getReadyToBlockChange(self):
        bres, bparam = self.getParamStruct('block',only_current=True)
        if bres:
            return bparam.get ("check_block_res", False)
        return super().getReadyToBlockChange()
    
    def setForcedBlockStatus( self, status : bool ):
        bres, bparam = self.getParamStruct('block',only_current=True)
        if bres:
            bparam["force_block"] = True
            bparam["force_block_status"] = status
        else:
            task_man = TaskManager()
            bparam = task_man.getParamBasedOptionsDict("block")
            if bparam == None:
                bparam = {"type":"block","block":False}
            bparam["force_block"] = True
            bparam["force_block_status"] = status
        self.setParamStruct( bparam )

    def isForcedBlocked(self):
        bres, bparam = self.getParamStruct('block',only_current=True)
        if bres:
            return bparam.get("force_block", False)
        return super().isForcedBlocked()

    def disableForcedBlockStatus( self ):
        bres, bparam = self.getParamStruct('block',only_current=True)
        if bres:
            bparam["force_block"] = False
            bparam["force_block_status"] = False
            self.setParamStruct( bparam )
     
    def checkBlock(self):
        # if self.getParent() and self.getParent().checkBlock():
            # return True
        bres, bparam = self.getParamStruct('block',only_current=True)
        if bres and 'force_block' in bparam and bparam['force_block']:
            force_block_status = bparam.get("force_block_status", False)
            if force_block_status:
                self.blockChildren()
            else:
                self.unBlockChildren()
        elif bres and 'block' in bparam:
            change_block_status_by_user = bparam.get("user_ctrl", False)
            if bparam['block']:
                block = False
                if 'reason' in bparam:
                    target = self.findKeyParam(bparam['target'])
                    if bparam.get("use_raw_value", True):
                        value = self.findKeyParam(bparam['value'])
                    else:
                        value = bparam['value']
                    self.updateUpdationInfo("Block check:")
                    self.updateUpdationInfo(f"target:{target}")
                    self.updateUpdationInfo(f"value:{value}")
                    if bparam['reason'] == "None":
                        self.updateUpdationInfo("Block without reason")
                        block = True
                    elif bparam['reason'].startswith("ValueArray"):
                        val_arr = value.split(",")
                        self.updateUpdationInfo(f"chck {target} in {val_arr}")
                        if bparam['reason'] == "ValueArray" and target in val_arr:
                            block = True
                        elif bparam['reason'] == "ValueArrayInv" and target not in val_arr:
                            block = True
                    elif bparam['reason'] == "Target":
                        if target == value:
                            self.updateUpdationInfo("Target = Value")
                            block = True
                    elif bparam['reason'] == "TargetInv":
                        if target != value:
                            self.updateUpdationInfo("Target != Value")
                            block = True
                    elif bparam['reason'] == "TargetMoreValue":
                        try:
                            if float(target) >= float(value):
                                self.updateUpdationInfo("Target > Value")
                                block = True
                        except:
                            pass
                    elif bparam['reason'] == "TargetLessValue":
                        try:
                            if float(target) < float(value):
                                self.updateUpdationInfo("Target < Value")
                                block = True
                        except:
                            pass
                    elif bparam['reason'] == "TargetTrue":
                        if target.lower() == 'true':
                            self.updateUpdationInfo("Target TRUE")
                            block = True
                    elif bparam['reason'] == "TargetFalse":
                        if target.lower() == 'false':
                            self.updateUpdationInfo("Target FALSE")
                            block = True
                if block != self.block_on:
                    bparam["check_block_res"] = True
                    if change_block_status_by_user:
                        user_allows_change_block = bparam.get("user_consent", False)
                        if user_allows_change_block:
                            if block:
                                self.blockChildren()
                            else:
                                self.unBlockChildren()
                            bparam["user_consent"] = False
                        
                    else:
                        if block:
                            self.blockChildren()
                        else:
                            self.unBlockChildren()
                else:
                    bparam["check_block_res"] = False
                self.setParamStruct( bparam )
            else:
                if self.block_on:
                    self.unBlockChildren()

        return super().checkBlock()
    
    def checkTags( self, tags : list[str]):
        res, param = self.getParamStruct('tag', True)
        if res:
            text = self.findKeyParam( param['text'] )
            if all(word in text for word in tags):
                return True
        return super().checkTags(tags)
    
    def afterActionerUpdateStep(self, opt = {}):
        bres, bparam = self.getParamStruct("bud",True)
        if bres:
            if "time" in opt:
                bparam["time"] = opt["time"]
            if "tasks_chain" in opt:
                bparam["tasks_chain"] = opt["tasks_chain"]
            bparam["branch_len"] = len(self.getAllParents())
            bparam["symbols"] = len(self.getMsgsText())

            self.setParamStruct(bparam)
        return super().afterActionerUpdateStep(opt)
    
    def transmitInfoToLinked(self, task : TaskDescription, input : TaskDescription):
        self.updateUpdationInfo(f"transmit from {self.getName()} to {task.target.getName()}")
        return super().transmitInfoToLinked(task, input)

    def checkRecordsOption(self, param):
        if 'check_manager' in param:
            if param['check_manager']:
                pass
            else:
                return param['input'] == 'records'
        return param['input'] == 'records' and self.manager.allowUpdateInternalArrayParam(self)


    def updateRecordedParam( self ):
        self.updateUpdationInfo(f"Update records\n")
        res, param = self.getParamStruct(param_name='write_branch', only_current=True)
        if not res:
            return
        
        try:
            path = Loader.getUniPath( self.findKeyParam( param['path_to_write'] ) )
            t_input = param['input']
            content = None

            s_method = param.get("save_method","param")

            if t_input == 'msgs':
                content = self.getMsgs(hide_task=False, add_task_name=True)
                rd.updateChatProposals( param, content, self.manager.getUpdateSessionId() )
                if s_method == "file":
                    wr.writeJsonToFile(path, content)
            elif t_input == 'trgs':
                targets = self.findKeyParam( param.get("target_tasks","") )
                names = Txt.convert_text_with_names_to_list( targets )
                content = []
                for name in names:
                    task : BaseTask = self.manager.getTaskByName( name )
                    task_data = {
                        "content": task.getPromptContentForCopyConverted(),
                        "role" : task.getPromptRoleForCopyConverted(),
                        "name": task.getName()
                    }
                    content.append(task_data)
                rd.updateChatProposals( param, content, self.manager.getUpdateSessionId() )
                if s_method == "file":
                    wr.writeJsonToFile(path, content)
            elif t_input == 'content':

                proposal = self.findKeyParam(param.get( "content_target", self.getLastMsgContentRaw() ))
                content = [{"role":"user","content":proposal}]
                rd.updateChatProposals( param, content, self.manager.getUpdateSessionId() )
                if s_method == "file":
                    wr.writeJsonToFile(path, param)
               
            elif self.checkRecordsOption(param):
                self.updateUpdationInfo( f"Open dial file by path: {path}" )
                if FileMan.checkExistPath(path):
                    with open(path, 'r',encoding='utf8') as f:
                        content = json.load(f)
                    chat = self.getTasksContent()
                    
                    if 'type' in content and content['type'] == 'records':
                        rres, naparam = rd.appendDataForRecord(content, chat)
                        if not rres:
                            self.updateUpdationInfo("Error on record data append")
                    else:
                        naparam = rd.createRecordParam(chat)
                else:
                    self.updateUpdationInfo( f"Create file for msgs with path: {path}" )
                    naparam = rd.createRecordParam(self.getTasksContent())


                wr.writeJsonToFile(path, naparam)

                self.updateUpdationInfo( self.getRecordedContentInfo( path ) )
            self.setParamStruct(param)

        except Exception as e:
            error_out = f"{self.getName()} got write branch dial error: {e}"
            print(error_out)
            self.updateUpdationInfo( error_out )

    def getProposalsFromTask(self):
        eres, eparam = self.getParamStruct("choices", True)
        if not eres:
            return
        examples = []
        logger.debug("getProposalsFromTask")
        self.updateUpdationInfo("getProposalsFromTask")
        
        split_type = eparam.get("split_type","")
        # sort_key = eparam.get("sortby","idx")
        if split_type == "gs_std":
            self.updateUpdationInfo("Genslides Standart")
            actions = self.findKeyParam( eparam.get("source","[]") )
            template = self.findKeyParam( eparam.get("jinja2_template",""))
            eparam["source_conv"] = actions
            eparam["jinja2_used"] = template
            jres, jacts, jreport = Loader.loadJsonFromTextStr( actions )
            eparam["json_report"] = jreport
            eparam["jinja2_report"] = "" 

            if jres and isinstance(jacts, dict):
                mres, mreport, mtext = Txt.jsonToMarkdown( jacts, template )
                eparam["jinja2_report"] = mreport
                if not mres:
                    self.updateUpdationInfo(f"Error template \n {mreport}")
                examples.append(mtext)
            else:
                logger.debug("No cmds dict %s", jreport)
                return
        elif split_type == "gs_actions":
            logger.debug("Genslides Actions")
            self.updateUpdationInfo("Genslides Actions")
            actions = self.findKeyParam( eparam.get("source","[]") )
            template = self.findKeyParam( eparam.get("jinja2_template",""))
            jres, jacts, jreport = Loader.loadJsonFromTextStr( actions )
            if jres and isinstance(jacts, list):
                for act in jacts:
                    actjson = Loader.convJsonToText( act )
                    if template != "":
                        mres, mreport, mtext = Txt.jsonToMarkdown( {"data": act}, template )
                        if mres:
                            acttext = mtext
                        else:
                            logger.debug("error %s", mreport)
                            self.updateUpdationInfo(f"Error template \n {mreport}")
                    else:
                        acttext = actjson
                    examples.append(acttext)
            else:
                logger.debug("No cmds list %s", jreport)
                return
        eparam["result"] = "\n".join(examples)
        self.setParamStruct( eparam )

    def getLabelDescription(self):
        res, param = self.getParamStruct( "label", True )
        if res and "description" in param:
            return True, param.get("description","")
        return super().getLabelDescription()

    def setAutoExeResult( self ):
        self.setParamStruct(self.getAutoExeResultParams())

    def getAutoExeResultParams ( self ):
        return {
            "type":"auto_exe_result",
            "autoexe":True
        }

    def checkAutoExeResult( self ):
        res, param = self.getParamStruct("auto_exe_result", True)
        if res:
            return param.get("autoexe", False)
        return False

    def resetAutoExeResult( self ):
        res, param = self.getParamStruct("auto_exe_result", True)
        if res:
            param["autoexe"] = False
            self.setParamStruct( param )

            
 