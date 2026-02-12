# ***************************************************************** #
# Purpose: Load Store Stocktake File
# Release Date: 18-OCT-2023 (release version)
# Last Update: 29-JAN-2024 (handle date format using PDTINV.exe)
# 
# ***************************************************************** #

import os
import configparser
import cx_Oracle
import datetime
from datetime import timedelta
import logging
import shutil
import sys
import zipfile


# ================================== START DEF BLOCK ===========================

''' ---------------------------------------------------
Function: CreateZipFile
Description: Create a zip file
    
--------------------------------------------------- '''
def CreateZipFile(src_dir, srcfilename):
    # arcname=srcfilename (zip file contains srcfile in it without its parent dirs.
    # arcname=None (zip file contains full parent dir(s) and the srcfile.
    archived_extension = '.zip'
    curwk_dir = os.getcwd()
    arch_file = os.path.join(curwk_dir, srcfilename + archived_extension)
    ##print("arch_file:", arch_file)
    
    if os.path.exists(arch_file):
        #print("file exists and removed it:", arch_file)
        os.remove(arch_file)
    
    try:
        with zipfile.ZipFile(srcfilename + archived_extension, 'a', compression=zipfile.ZIP_DEFLATED,compresslevel=None) as zf:
            zf.write(os.path.join(src_dir, srcfilename), arcname=srcfilename)
            ##print("arch_file is created:", os.path.join(src_dir, srcfilename) +  archived_extension)
                
    except Exception as err:
        #print("CreateZipFile ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| CreateZipFile ErrMsg:" + str(err))

def GetAppSetting(cfgPath, cfgFile, cfgSession, cfgKey):
    try:
        # Read veriables from configuration file
        config = configparser.ConfigParser()
        config.read(os.path.join(cfgPath, cfgFile))

        return config.get(cfgSession, cfgKey)
    except Exception as err:
        #print("GetAppSetting ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| GetAppSetting ErrMsg:" + str(err))
        return None

''' ---------------------------------------------------
Function: MoveFile
Description: Move a file from source to target directory
    
--------------------------------------------------- '''
def MoveFile(full_src_file, dst_dir):
    if bool(full_src_file) is False:
        #print("full_src_file is empty", full_src_file)
        return
    
    try:
        existed_file = os.path.join(dst_dir, os.path.basename(full_src_file))
        if os.path.exists(existed_file):
            os.remove(existed_file)
            #print("An existing file found,", existed_file, "delete it before moving new file in")
            logging.info("| " + str(time_stamp) + "| Found an existing file " + existed_file + " overwrite it with new archived file")
        
        if os.path.exists(full_src_file):
            shutil.move(full_src_file, dst_dir)
            #print("Source file found", full_src_file, "moved it to", dst_dir)
            #logging.info("| " + str(time_stamp) + "| The file moved to " + dst_dir)
        else:
            #print("Archived file not created", time_stamp)
            logging.info("| " + str(time_stamp) + "| Archived file not created" + str(time_stamp))
                
    except Exception as err:
        #print("MoveFile ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| MoveFile ErrMsg:" + str(err))
        

''' ---------------------------------------------------
Function: InitializeOracleDBLib
Description: Initialize using Oracle Instant Client Lib
    
--------------------------------------------------- '''
# Oralce initializtion
def InitializeOracleDBLib(oraLibDir):
    try:
        cx_Oracle.init_oracle_client(lib_dir=oraLibDir)

    except Exception as err:
        #print("InitializeOracleDBLib ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| InitializeOracleDBLib ErrMsg:" + str(err) + "| Exit application!")
        sys.exit(1)
        
''' --------------------------------------------------
Function: CheckStakeLoc
Description: check stock take location
    
-------------------------------------------------- '''
def Execute_SQL(mConnection, mSQL):
    mCursor = mConnection.cursor()
    
    try:
        result = mCursor.execute(mSQL)
        mConnection.commit()
        
    except cx_Oracle.Error as err:
        #print("Execute_SQL ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| Execute_SQL ErrMsg:" + str(err))
        raise Exception(err)
        
''' --------------------------------------------------
Function: ReformatDate
Description: Covert a string of stocktake date to
    date format required

-------------------------------------------------- '''
def ReformatDate(aDay):
    # Input: aDay in format of (ddmmyyyy) | Output: aRefmtDay in format (yyyy-mm-dd hh:mm:ss)
    original_format = "%Y-%m-%d"
    new_format = "%Y/%m/%d"
    ### fmtDate = str(aDay[4:8]) + "-" + str(aDay[2:4]) + "-" + str(aDay[0:2])
    if int(aDay[0:2]) <= 12 and int(aDay[2:4]) > 12:
        # This is a CUL/SMS srtore with date format with mmddyyyy
        fmtDate = str(aDay[4:8]) + "-" + str(aDay[0:2]) + "-" + str(aDay[2:4])
    else:
        # This is a ACC/NCR store with date format as ddmmyyyy
        fmtDate = str(aDay[4:8]) + "-" + str(aDay[2:4]) + "-" + str(aDay[0:2])          
    
    aRefmtDay = datetime.datetime.strptime(fmtDate, original_format).strftime(new_format)
    return aRefmtDay
    
''' --------------------------------------------------
Function: SaveCycleItem
Description: Save items from detail lines into
    NWC_STAKE_STAGE table
    
-------------------------------------------------- '''
def SaveCycleItem(mConnection, mSQL, mDataList):
    mCursor = mConnection.cursor()
    
    try:
        mCursor.executemany(mSQL, mDataList)
        mConnection.commit()

    except cx_Oracle.IntegrityError as err:
        #print("Record already exists")
        logging.info("| " + str(time_stamp) + "| cx_Oracle.IntegrityError:" + str(err))
        raise Exception(err)
    
    except Exception as err:
        #print("SaveCycleItem ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| SaveCycleItem ErrMsg:" + str(err))
        raise Exception(err)
    
    finally:
        mCursor.close()
        

''' --------------------------------------------------
Function: ValidateStoreFile
Description: Validates text file for:
    header line
    trailer line
    valid store #
    valid cycle count
    duplicate file
-------------------------------------------------- '''
def ValidateStoreFile(sLine):
    result = ""
    if sLine[0:5].upper() == "FHEAD":
        result = "Read Headline: " + sLine
    elif sLine[0:5].upper() == "FDETL":
        result = "Read Detailline: " + sLine
    elif sLine[0:5].upper() == "FTAIL":
        result = "Read Trailline: " + sLine
    else:
        result = "Not Valid line"

    return result


''' --------------------------------------------------
Function: WriteInvalidRec
Description: Write item record had error messages into
    NWC_STAKE_LOAD_ERROR_RP table

-------------------------------------------------- '''
def WriteInvalidRec(mConnection, mSQL, mDataList):
    mCursor = mConnection.cursor()
    
    try:
        mCursor.executemany(mSQL, mDataList)
        mConnection.commit()

    except cx_Oracle.IntegrityError:
        logging.info("| " + str(time_stamp) + "| WriteInvalidRec ErrMsg:" + str(err))
    
    except Exception as err:
        #print("WriteInvalidRec ErrMsg:", str(err))
        logging.info("| " + str(time_stamp) + "| WriteInvalidRec ErrMsg:" + str(err))
    
    else:
        #print("Record added")
        logging.info("| " + str(time_stamp) + "| Message(s) added inot NWC stock take report table.")
        
    finally:
        mCursor.close()


''' ------------------------------------------------------
Function: LoadStocktakeFile
Description: Paser source file and add items into a list

------------------------------------------------------ '''
def LoadStocktakeFile(mConnection, srcPath, srcFile):
    # Find total non-empty lines in the source file
    fSource = open(srcPath + srcFile, "r")
    detail_line_count = sum(1 for line in fSource if line.rstrip())
    #print('Total lines:', detail_line_count)

    lDetailLines = 0
    lDetailQty = 0
    itemList = []       #declare a List[] holding inventory key fields of detail line
    
    try:
        #open(srcFullFileName, "r")
        mCursor = mConnection.cursor()
        
        with open(os.path.join(srcPath, srcFile), "r") as f:
            aLine = f.readline()
            while aLine:
                # Reset variables for reading each line
                sSql = ""
                sWhere = ""
                result = ""
                errItemList = []
                successList = []

                if aLine[0:5].upper() == "FHEAD":
                    # Get VDATE from Period Table
                    sSql = msGET_DATE_SQL
                    results = mCursor.execute(sSql)
                    #print("msGET_DATE_SQL =", sSql, "return:", results)
                
                    for row in results:
                        if row is None:
                            raise Exception("No Vdate returned")
                        else:
                            dbVDate = str(row[0])
                            #print("Vdate returned: ", row[0])
                
                    # Check if file header is valid
                    keylength_header = len(aLine[0:26].strip())
                    if keylength_header < 25:
                        logging.info("| " + str(time_stamp) + "| Invalid record identifier")
                        # Return an empty list
                        return list()
                        
                    
                    # Get store number and then validate it
                    mvStoreNum = int(aLine[6:9])                            #store
                    #print("Store read from file header:", mvStoreNum)
                    sSql = msCHECK_STORE_SQL + "'" + str(mvStoreNum) + "'"
                    results = mCursor.execute(sSql)
                    #print("msCHECK_STORE_SQL: ", sSql, "return:", results)
                    for row in results:
                        if row is None:
                            raise Exception("5504")
                            logging.info("| " + str(time_stamp) + "| Invalid store - " + str(mvStoreNum))
                        elif row[0] != mvStoreNum:
                            raise Exception("5504")
                            logging.info("| " + str(time_stamp) + "| Invalid store - " + str(mvStoreNum))
                        else:
                            #print("A valid store returned: ", row[0])
                            logging.info("| " + str(time_stamp) + "| A valid store - " + str(row[0]))
                
                
                    # Get store Cycle Count and then validate it
                    mvCycleCount = int(aLine[9:17])                         #cycle count
                    #print("Cycle count read from file header:", mvCycleCount)
                    sSql = msCHECK_CYCLE_COUNT_SQL + "'"  + str(mvCycleCount) + "'"
                    results = mCursor.execute(sSql)           
                    for row in results:
                        if row is None:
                            raise Exception("5505")
                            break
                        elif row[0] != mvCycleCount:
                            raise Exception("5505")
                            logging.info("| " + str(time_stamp) + "| Invalid cycle count - " + str(row[0]))
                            break
                        else:
                            logging.info("| " + str(time_stamp) + "| A valid cycle count - " + str(row[0]))
                
                    # Check if warehouse & cycle count are in STAKE_LOCATION table
                    sWhere = "WHERE CYCLE_COUNT = '" + str(mvCycleCount) + "' AND STORE = '" + str(mvStoreNum) + "'"
                    sSql = msCHECK_STAKE_LOC_SQL + sWhere
                    
                    results = mCursor.execute(sSql).fetchone()
                    if results is None:
                        raise Exception("5508")
                        logging.info("| " + str(time_stamp) + "| No Stake Location found")
                    else:
                        logging.info("| " + str(time_stamp) + "| A valid Stake Location - " + str(results))

                    # Check for duplicate file
                    sWhere = "WHERE CYCLE_COUNT = '" + str(mvCycleCount) + "' AND STORE = '" + str(mvStoreNum) + "'"
                    sSql = msCHECK_FOR_DUP_SQL + sWhere
                    mCursor.execute(sSql)
                    results = mCursor.fetchone()
                    #print("Check duplicate query: ", sSql)
                
                    if results is None:
                        logging.info("| " + str(time_stamp) + "| No duplicate")
                    else:
                        logging.info("| " + str(time_stamp) + "| Duplicate found")
                        raise Exception("5506")
                

                    # ================================================================================= #
                    # ACC and NCR(SL stores) use the new program PDTInventory.exe (64 bit windows)
                    # Date format is ddmmyyyy
                    # 
                    # CUL (SL stores) uses the old progarm PDTINV.exe (32bit Windows)
                    # Date format is mmddyyyy
                    #
                    # Updated on 2024-01-29
                    # ================================================================================= #
                    
                    # Get inventory date and reformat it
                    mvTakeDate = aLine[17:25]                   #ddmmyyyy (ACC/NCR) or mmddyyyy (CUL)
                    #print(str(mvStoreNum) + "-" + str(mvCycleCount) + "-" + str(mvTakeDate))

                    # *******************************  HANDLE DATE FORMAT **************************** #
                    # mvVDate format as yyyy-mm-dd hh:mm:ss
                    format = '%Y%m%d'
                    if int(mvTakeDate[0:2]) <= 12 and int(mvTakeDate[2:4]) > 12:
                        # This is a CUL/SMS srtore with date format with mmddyyyy
                        fmtDate = str(mvTakeDate[4:8]) + str(mvTakeDate[0:2]) + str(mvTakeDate[2:4])
                    else:
                        # This is a ACC/NCR store with date format as ddmmyyyy
                        fmtDate = str(mvTakeDate[4:8]) + str(mvTakeDate[2:4]) + str(mvTakeDate[0:2])
                    
                    # ***************************** END HANDLE DATE FORMAT *************************** #
                    
                    # mvVDate using date of stocktake file loaded
                    mvLoadDate = datetime.datetime.now().strftime('%Y%m%d')
                    mvVDate = datetime.datetime.strptime(mvLoadDate, format).date()
                    #print("Change format of mvTakeDate: ", mvTakeDate, "as", mvVDate)

                elif aLine[0:5].upper() == "FDETL":
                    try:
                        mvWh = -1                               # Default warehouse number.
                        mvItemId = (aLine[16:29]).strip()       # Get Item Id. Mid(msTextLine, 17, 13)
                        mvQty = aLine[40:44]                    # Get quantity Mid(msTextLine, 41, 4)
                        mvLocRetail = aLine[33:40]              # Get Retail price. Mid(msTextLine, 34, 7)
                        mvDept = (aLine[29:33]).strip()         # Get Department Mid(msTextLine, 30, 4)
                        mvProcessStatus = "L"                   # Default process status.
                        mvLocation = (aLine[12:16]).strip()     # Get location description. Mid(msTextLine, 13, 4)

                        # Validate above variables before adding into itemList[]
                        if len(mvLocRetail.strip()) > 0:
                            mvLocRetail = float(mvLocRetail)/100
                        else:
                            mvLocRetail = 0

                        # Add item into itemList[]
                        itemList.append((mvCycleCount, mvStoreNum, mvWh, mvItemId, mvQty, mvLocRetail, mvDept, mvProcessStatus, mvLocation, mvVDate))
                
                        # Detail line count and accumulate quantity used for valication in TRAIL session  
                        lDetailLines += 1                       # Increment detail line counter.
                        lDetailQty = lDetailQty + int(mvQty)    # Add to detail total quantity.      
                    except Exception as err:
                        raise Exception("5510")
                
                elif aLine[0:5].upper() == "FTAIL":           
                    total_lines_trail = int(aLine[5:14])    #total lines Mid(msTextLine, 6, 8)
                    total_qty_trail= int(aLine[14:-1])      #total qty Right(msTextLine, 13)
                    #print(str(total_lines_trail) + "-" + str(total_qty_trail))
            
                    if lDetailLines != total_lines_trail:
                        #print("Total detail lines count", str(lDetailLines + 1), "do not match read from TRAIL", str(total_lines_trail))
                        raise Exception("5509")
                    if lDetailQty != total_qty_trail:
                        #print("Sum total qty in source file", str(lDetailQty), "do not match read from TRAIL", str(total_qty_trail))
                        raise Exception("5511")

                aLine = f.readline()

        # Built sucessList with success message and add into reporting table
        create_date = datetime.datetime.now().replace(microsecond=0).isoformat(' ')    
        # fmtDate in yyyy-mm-dd format which is from stocktake file header
        #fmtDate = str(mvTakeDate[4:8]) + "-" + str(mvTakeDate[2:4]) + "-" + str(mvTakeDate[0:2])
        if int(mvTakeDate[0:2]) <= 12 and int(mvTakeDate[2:4]) > 12:
            # This is a CUL/SMS srtore with date format with mmddyyyy
            fmtDate = str(mvTakeDate[4:8]) + "-" + str(mvTakeDate[0:2]) + "-" + str(mvTakeDate[2:4])  
        else:
            # This is a ACC/NCR store with date format as ddmmyyyy
            fmtDate = str(mvTakeDate[4:8]) + "-" + str(mvTakeDate[2:4]) + "-" + str(mvTakeDate[0:2])
            
        mvVDate = ReformatDate(mvTakeDate)
        mvSuccessMessage = srcFile + " file processed"
        successList.append((create_date, mvVDate, mvCycleCount, mvStoreNum, -1, None, None, None, None, None, mvSuccessMessage))
        WriteInvalidRec(connection, msINSERT_ERROR, successList)
        
        # Reture store stocktake itemList
        return itemList

    except Exception as err:
        # err description contains (ErrCode####) if raising error occurred
        error_code= str(err)
    
        if error_code == "5500":                                                #mlERR_INVALID_RECORD_IDENT = 5500
            mvErrMessage = msERR_INVALID_RECORD_IDENT_DESCR + " ErrCode: 5500"
        elif error_code == "5501":                                              #mlERR_INVALID_LOC_TYPE = 5501
            mvErrMessage = msERR_INVALID_LOC_TYPE_DESCR + " ErrCode: 5501"
        elif error_code == "5502":                                              #mlERR_NO_HEADER_REC = 5502
            mvErrMessage = msERR_NO_HEADER_REC_DESCR + " ErrCode: 5502"
        elif error_code == "5503":                                              #mlERR_NO_TRAILER_REC = 5503
            mvErrMessage = msERR_NO_TRAILER_REC_DESCR + " ErrCode: 5503"
        elif error_code == "5504":                                              #mlINVALID_STORE = 5504
            mvErrMessage = msINVALID_STORE_DESCR + " ErrCode: 5504"
        elif error_code == "5505":                                              #mlINVALID_CYCLE_COUNT = 5505
            mvErrMessage = msINVALID_CYCLE_COUNT_DESCR + " ErrCode: 5505"
        elif error_code == "5506":                                              #mlDUPLICATE_FILE = 5506
            mvErrMessage = msDUPLICATE_FILE_DESCR + " ErrCode: 5506"
        elif error_code == "5507":                                              #mlINVALID_WH = 5507
            mvErrMessage = msINVALID_WH_DESCR + " ErrCode: 5507"
        elif error_code == "5508":                                              #mlNO_STAKELOC = 5508
            mvErrMessage = msNO_STAKELOC_DESCR + " ErrCode: 5508"
        elif error_code == "5509":                                              #mlINVALID_DETAIL_LINES = 5509
            mvErrMessage = msINVALID_DETAIL_LINES_DESCR + " ErrCode: 5509"
        elif error_code == "5510":                                              #mlNO_DETAILS = 5510
            mvErrMessage = msNO_DETAILS_DESCR + " ErrCode: 5510"
        elif error_code == "5511":                                              #mlINVALID_DETAIL_QTY = 5511
            mvErrMessage = msINVALID_DETAIL_QTY_DESCR + " ErrCode: 5511"
        elif error_code == "5512":                                              #mlINVALID_STORE_FILE = 5512
            mvErrMessage = msINVALID_STORE_FILE_DESCR + " ErrCode: 5512"
        else:
            mvErrMessage = "An unexpect errror occurred. " + str(err)      #str(err)

    
        logMsg = "An error occurred when loading file from " + srcPath + srcFile + ". ErrMsg: " + mvErrMessage + ' ' + srcFile
    
        #print("logMsg as ", logMsg)
        logging.info("| " + str(time_stamp) + "| " + logMsg)

        # Built errItemList with error message
        create_date = datetime.datetime.now().replace(microsecond=0).isoformat(' ')    
        mvVDate = dbVDate
    
        errItemList.append((create_date, mvVDate, mvCycleCount, mvStoreNum, -1, None, None, None, None, None, mvErrMessage))
        WriteInvalidRec(connection, msINSERT_ERROR, errItemList)

        # Return an empty list
        return list()
    
    finally:
        f.close()
        mCursor.close()

# =================================== END DEF BLOCK ============================


# ############################################################################ #
# *************** MAIN SESSION OF LOADING STORE INVENTORY FILE *************** #
# ############################################################################ #

# --------------------- Variables in this module level -------------------------

app_config_path = os.getcwd()
app_config_file = "StocktakeAppConfig.ini"

app_log_full_name = GetAppSetting(app_config_path, app_config_file, 'AppLogDir', 'log_full_name')
log_filename, log_fileextention = os.path.splitext(app_log_full_name)
app_log_full_name = log_filename + '_' + datetime.datetime.now().strftime('%Y%m%d') + log_fileextention

logging.basicConfig(level = logging.INFO, filename = app_log_full_name)

src_dir = GetAppSetting(app_config_path, app_config_file, 'FileDir', 'stk_wk_dir')
src_file_mask = GetAppSetting(app_config_path, app_config_file, 'FileExt', 'stk_src_ext')

bkp_dir = GetAppSetting(app_config_path, app_config_file, 'FileDir', 'stk_bkp_dir')
bkp_file_mask = GetAppSetting(app_config_path, app_config_file, 'FileExt', 'stk_bkp_ext')

except_dir = GetAppSetting(app_config_path, app_config_file, 'FileDir', 'stk_except_dir')
except_file_mask = GetAppSetting(app_config_path, app_config_file, 'FileExt', 'stk_err_ext')

ora_lib_dir = GetAppSetting(app_config_path, app_config_file, 'OraLibDir', 'OraInstClientLib')
time_stamp = datetime.datetime.now()

# -------------------- Set SQL strings in use for stock loading -----------------
msGET_DATE_SQL = 'SELECT VDATE From PERIOD'
msCHECK_STORE_SQL = 'SELECT * From STORE WHERE STORE = '
msCHECK_CYCLE_COUNT_SQL = 'SELECT * FROM STAKE_HEAD WHERE CYCLE_COUNT = '
msCHECK_FOR_DUP_SQL = "SELECT * FROM NWC_STAKE_STAGE "
msCHECK_WH_SQL = "SELECT * From WH WHERE WH = "
msGET_ACTIVE_CYCLE_COUNT_SQL = "SELECT CYCLE_COUNT FROM STAKE_HEAD "\
      "WHERE DELETE_IND='N' AND STORE_OR_WAREHOUSE='W'"
msCHECK_STAKE_SKU_LOC_SQL = "SELECT COUNT(*) REC_COUNT FROM STAKE_SKU_LOC "
msCHECK_STAKE_LOC_SQL = "SELECT CYCLE_COUNT FROM STAKE_LOCATION "

msINSERT_ITEM = "INSERT INTO NWC_STAKE_STAGE (Cycle_Count,Store,Wh,Item_id,Qty,Loc_Retail,Dept,Process_Status,"\
                "Location_Desc,Load_Date) VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9, :10)"

msINSERT_ERROR = "INSERT INTO NWC_STAKE_LOAD_ERROR_RPT "\
                 "(Create_Date,Cycle_Count_Date,Cycle_Count,Store,Wh,Item_Id,Qty,Loc_Retail,Dept,Location_Desc,Error_Message) "\
                 "VALUES (To_Date(:1, 'yyyy/mm/dd hh24:mi:ss'), To_Date(:2, 'yyyy/mm/dd hh24:mi:ss'), :3, :4, :5, :6, :7, :8, :9, :10, :11)"


# ------------------- Declare error codes for store stocktake -------------------
msSVR_SOURCENAME = "MbStockTake.clsNwcStockTake"
mlERR_INVALID_RECORD_IDENT = 5500
msERR_INVALID_RECORD_IDENT_DESCR = "Invalid record identifier - "
mlERR_INVALID_LOC_TYPE = 5501
msERR_INVALID_LOC_TYPE_DESCR = "Invalid location type - "
mlERR_NO_HEADER_REC = 5502
msERR_NO_HEADER_REC_DESCR = "Header record missing - "
mlERR_NO_TRAILER_REC = 5503
msERR_NO_TRAILER_REC_DESCR = "Trailer record missing - "
mlINVALID_STORE = 5504
msINVALID_STORE_DESCR = "Invalid store number - "
mlINVALID_CYCLE_COUNT = 5505
msINVALID_CYCLE_COUNT_DESCR = "Invalid cycle count - "
mlDUPLICATE_FILE = 5506
msDUPLICATE_FILE_DESCR = "Duplicate file - "
mlINVALID_WH = 5507
msINVALID_WH_DESCR = "Invalid warehouse number - "
mlNO_STAKELOC = 5508
msNO_STAKELOC_DESCR = "No Stock Take Location - "
mlINVALID_DETAIL_LINES = 5509
msINVALID_DETAIL_LINES_DESCR = "Detail count does not match Trailer - "
mlNO_DETAILS = 5510
msNO_DETAILS_DESCR = "No Detail lines - "
mlINVALID_DETAIL_QTY = 5511
msINVALID_DETAIL_QTY_DESCR = "Detail quantity does not match Trailer - "
mlINVALID_STORE_FILE = 5512
msINVALID_STORE_FILE_DESCR = "Store does not match RW location - "


# ----------------- Set variables for store stocktake -----------------
msSourceFile = ""
msLocType = ""          
mlSrcFileNum = 0 
msTextLine = "" 
mlTrxLevel = 0

# Set variables for store stock item
mvCycleCount = ""               # Cycle count.
mvStoreNum = ""                 # Store number.
mvWh = ""                       # Warehouse number.
mvItemId = ""                   # Item ID.
mvQty  = ""                     # Quantity ordered
mvLocRetail = ""                # Retail Price.
mvDept = ""                     # Department number.
mvProcessStatus = ""            # Process Status.
mvLocation = ""                 # Location description.
mvTakeDate = ""                 # Stock take date.
mvVDate = ""                    # System V Date.

#now = datetime.datetime.now()
#mvCreate_date = str(now)[:19]      # Create date of item read
mvCreate_date = str(time_stamp)[:19]   # Create date of item read
mvErrMessage = ""               # Error message


try:
    # Initialize using Oracle Instant Client Libraries
    InitializeOracleDBLib(ora_lib_dir)
    logging.info("| " + str(time_stamp) + "| Start to process store stocktake files... ")
    
    dsn_tns = GetAppSetting(app_config_path, app_config_file, 'OraDBConnection', 'dsn_tns')
    username = GetAppSetting(app_config_path, app_config_file, 'OraDBConnection', 'username')
    userpwd = GetAppSetting(app_config_path, app_config_file, 'OraDBConnection', 'userpwd')

    connection = cx_Oracle.connect(user=username, password=userpwd, dsn=dsn_tns)

    # --------- Step 01: Load source stake file and Process it ----------------
    
    # Get the list of all files in stock take directory
    #src_dir_list = os.listdir(src_dir)      #files and sub-dir
    #files = os.listdir(src_dir)

    stk_file_list = []
    for file in os.listdir(src_dir):
        if file.endswith(src_file_mask) or file.endswith(src_file_mask.upper()):
            stk_file_list.append(file)
            #print("file with mask matched: ", file)
            
            # Load store stock file
            #item_list = []
            item_list = LoadStocktakeFile(connection, src_dir, file)
            ##print("item list: ", item_list)

            # Handle return from LoadStocktakeFile call
            if bool(item_list):
                try:
                    SaveCycleItem(connection, msINSERT_ITEM, item_list)
                    logging.info("| " + str(time_stamp) + "| Store stocktake file is loaded - " + file)

                    # Zip it and move to Backup folder
                    CreateZipFile(src_dir, file)
                    logging.info("| " + str(time_stamp) + "| CreateZipFile is completed - " + src_dir + file)
                    
                except Exeption as err:
                    logging.info("| " + str(time_stamp) + "| ErrMsg:" + str(err))
                    new_file_name = os.path.splitext(file)[0] + except_file_mask
                    os.rename(os.path.join(src_dir, file), os.path.join(src_dir, new_file_name))
                    logging.info("| " + str(time_stamp) + "| Rename source file as " + src_dir + new_file_name)   
                    
            else:
                new_file_name = os.path.splitext(file)[0] + except_file_mask
                os.rename(os.path.join(src_dir, file), os.path.join(src_dir, new_file_name))
                logging.info("| " + str(time_stamp) + "| Rename source file as " + src_dir + new_file_name)                
            

    # --------- Step 02: House cleanup for processed or reject files ----------

    # Move rejected stock take file to Exception folder
    except_move_count = 0
    for file in os.listdir(src_dir):
        if file.endswith(except_file_mask) or file.endswith(except_file_mask.upper()):
            file_full_path = os.path.join(src_dir, file)
            MoveFile(file_full_path, except_dir)
            except_move_count += 1
            #print('MoveFile(file_full_path, except_dir): ', file_full_path + ' to ' + except_dir)
            
    if bool(except_move_count):
        logging.info("| " + str(time_stamp) + "| Total rejected files moved to Except folder: " + str(except_move_count))

    # Move archived files from current Python script to Backups folder with archived formetted
    cwk_dir = os.getcwd()
    backup_move_count = 0
    for file in os.listdir(cwk_dir):        
        if file.endswith(bkp_file_mask) or file.endswith(bkp_file_mask.upper()):
            file_full_path = os.path.join(cwk_dir, file)
            
            # Move archived file to a sub-folder in Backups folder
            today_folder_name = str(datetime.date.today().strftime('%Y%m%d'))
            bkp_subfolder_path = bkp_dir + today_folder_name
            if not os.path.exists(bkp_subfolder_path):
                os.mkdir(bkp_subfolder_path)
                
            MoveFile(file_full_path, bkp_subfolder_path)
            backup_move_count += 1

    if bool(backup_move_count):
        logging.info("| " + str(time_stamp) + "| Total archived files moved to Backup folder: " + str(backup_move_count))
        
    # Delete store stocktake file after archived files and rejected files moved
    for file in stk_file_list:
        if bool(file):
            os.remove(os.path.join(src_dir, file))
            #print("stk_file_list:", stk_file_list)

except Exception as err:
    logging.info("| " + str(time_stamp) + "| " + "If an error occurred when processing stocktake file, check error log table for details.")
    #print("An error occuured during application ran. ErrMsg: " + str(err))
    
finally:
    connection.close()

logging.info("| " + str(time_stamp) + "| End of processing store stocktake files!" + "\n")

#print("*************** End of loading store inventory files ***************")
