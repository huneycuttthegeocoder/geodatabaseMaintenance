import arcpy, arcgis, os, sys, time, datetime, smtplib, logging, linecache, traceback, csv
from arcpy import env


env.overwriteOutput = 1

def SendEmail(sub, msg):
    EmailConn = smtplib.SMTP('', ) #mail server and port ('mail.domain.tlds', port)
    EmailConn.starttls()
    sender = '' #email
    receiver = '' #email
    message = """From:  <''> #sender name and email: Name <'email'>
To:  <''> # receiver name and email: Name <'email'>
Subject: %s. 

%s 
""" % (sub, msg)

    EmailConn.sendmail(sender, receiver, message)


###CONNECTED USERS AND DISCONNECT USERS AND DISABLE ACCEPT CONNECTIONS

csvfileopen = open(r"\DatabaseMaintenance\CompleteLogs\ConnectedPeople", "a") #existing completed logs csv file path
ConnectedFile = open(r'\DatabaseMaintenance\TempLogs\ConnectedPeople.txt', 'r+') #existing temp logs txt file path
ConnectedFile.truncate(0)
excludeUsers = [""] # any excluded users
try:
    for root, dirs, files in os.walk(r"\DatabaseMaintenance\Script\DatabaseConnections"): #folder with sde connections
        for filename in files:
            if filename.endswith(".sde"):
                DatabaseConnections = (os.path.join(root, filename))
                # print(DatabaseConnections)
                ConnectedUsers = arcpy.ListUsers(DatabaseConnections)
                # print (ConnectedUsers)
                for Connection in ConnectedUsers:
                    ConnList = [({'UserName' : Connection.Name, 'MachineName' : Connection.ClientName, 'ConnectionTime' : Connection.ConnectionTime, 'SDE ID' : Connection.ID, 'DirectConnection' : Connection.IsDirectConnection, 'Database' : os.path.basename(DatabaseConnections)})]                       
                    # print (ConnList)
                    fieldnames = ['UserName', 'MachineName', 'ConnectionTime', 'SDE ID', 'DirectConnection', 'Database']
                    writer = csv.DictWriter(csvfileopen, fieldnames=fieldnames)
                    writer.writerows(ConnList)
                    
                    
                    if Connection.Name not in excludeUsers:
                        ConnEmailList = ["SDE: {0}, Username: {1}, Connected Machine: {2}".format(os.path.basename(DatabaseConnections), Connection.Name, Connection.ClientName) + "\n"]
                        ConnString = "".join(map(str, ConnEmailList))
                        ConnectedFile.write(ConnString)
                        try:
                            arcpy.DisconnectUser(DatabaseConnections, 'ALL')
                            arcpy.AcceptConnections(DatabaseConnections, False)
                        except:
                            print ("Failed to disconnect")
                            arcpy.AcceptConnections(DatabaseConnections, True)
except:
    print(traceback.format_exc())
    SendEmail("Database Maintenance Script Failed", "Script failed at getting connected users and disconnecting them and was stopped" + "\n\n" + traceback.format_exc())
    arcpy.AcceptConnections(DatabaseConnections, True)
    exit()

csvfileopen.close()
ConnectedFile.close()

try:
    if os.path.getsize(r'\DatabaseMaintenance\TempLogs\ConnectedPeople.txt') > 0: #existing temp logs txt file path
        with open(r'\DatabaseMaintenance\TempLogs\ConnectedPeople.txt', 'r+') as txt: #existing temp logs txt file path
            txtstr = (''.join(map(str,txt.readlines())))
            SendEmail("Connected Users during Database Maintenance","These users were disconnected:" + "\n\n" + txtstr)
    else:
        print ('Didnt have to send an email')

except:
    print ('Something happen to not send email')
    SendEmail("Database Maintenance Script Failed", "Script failed at sending email for connected users and was stopped" + "\n\n" + traceback.format_exc())
    arcpy.AcceptConnections(DatabaseConnections, True)
    exit()


###DATABASE Maintenance
try:
    RecPostLogFolder = "\DatabaseMaintenance\TempLogs" #temp logs folder
    for root, dirs, files in os.walk(r"\DatabaseMaintenance\Script\DatabaseConnections"): #folder with sde connections
        for filename in files:
            if filename.endswith(".sde"):
                DatabaseConnections = (os.path.join(root, filename))
                basefile = os.path.basename(DatabaseConnections)
                base = os.path.splitext(basefile)[0]
                arcpy.ReconcileVersions_management(DatabaseConnections, "ALL_VERSIONS", '<Schema.DEFAULT', '<VERSION UNDER DEFAULT', "LOCK_ACQUIRED", "ABORT_CONFLICTS", "BY_OBJECT", "FAVOR_EDIT_VERSION", "POST", "KEEP_VERSION", RecPostLogFolder + "\\" + base + ".txt") #update schema and version under default
                arcpy.Compress_management(DatabaseConnections)

                arcpy.env.workspace = DatabaseConnections
                userName = arcpy.Describe(DatabaseConnections).connectionProperties.user
                dataList = [arcpy.ListTables('*.' + userName + '.*')] + [arcpy.ListFeatureClasses('*.' + userName + '.*')] + [arcpy.ListRasters('*.' + userName + '.*')]
                for dataset in arcpy.ListDatasets('*.' + userName + '.*'):
                    dataList += arcpy.ListFeatureClasses(feature_dataset=dataset)

                arcpy.RebuildIndexes_management(DatabaseConnections, "SYSTEM", dataList, "ALL")
                arcpy.AnalyzeDatasets_management(DatabaseConnections, "SYSTEM", dataList, "ANALYZE_BASE", "ANALYZE_DELTA", "ANALYZE_ARCHIVE")
except:
    print (traceback.format_exc())
    SendEmail("Database Maintenance Script Failed", "Script failed at Database Maintenance and was stopped" + "\n\n" + traceback.format_exc())
    arcpy.AcceptConnections(DatabaseConnections, True)
    exit()

try:
    RecPostLogFolder = "\DatabaseMaintenance\TempLogs" #temp logs folder
    for root, dirs, files in os.walk(RecPostLogFolder):
        for filename in files:
            if filename.endswith(".txt"):
                RecPostLogFiles = (os.path.join(root, filename))
                #print (RecPostLogFiles)
                log = open(RecPostLogFiles, "r")
                for line in log.readlines():
                    if "Conflicts found" in line:
                        basefile = os.path.basename(RecPostLogFiles)
                        base = os.path.splitext(basefile)[0]
                        #print ("Conflict found in " + base)
                        SendEmail("Conflict in Reconcile/Post","Conflict found in " + base)
except:
    print (traceback.format_exc())
    SendEmail("Database Maintenance Script Failed", "Script failed at sending email when conflict occurs and was stopped" + "\n\n" + traceback.format_exc())
    arcpy.AcceptConnections(DatabaseConnections, True)
    exit()

###ACCEPT CONNECTIONS AGAIN
try:
    for root, dirs, files in os.walk(r"\DatabaseMaintenance\Script\DatabaseConnections"): #folder with sde connections
        for filename in files:
            if filename.endswith(".sde"):
                DatabaseConnections = (os.path.join(root, filename))
                arcpy.AcceptConnections(DatabaseConnections, True)
except:
    print (traceback.format_exc())
    SendEmail("Database Maintenance Script Failed", "Script failed at Accepting Connections again and was stopped" + "\n\n" + traceback.format_exc())
    exit()

try:
    RecPostLogFolder = r"\DatabaseMaintenance\TempLogs" #temp logs folder
    CompleteRecPostLog = open(r"\DatabaseMaintenance\CompleteLogs\CompleteLog.txt", "a") #completed log text file
    for root, dirs, files in os.walk(RecPostLogFolder):
        for filename in files:
            if filename.endswith(".txt"):
                RecPostLogFiles = (os.path.join(root, filename))
                basefile = os.path.basename(RecPostLogFiles)
                base = os.path.splitext(basefile)[0]
                print (RecPostLogFiles)
                logs = open(RecPostLogFiles, "r")
                currentDT = datetime.datetime.now()
                CompleteRecPostLog.writelines((currentDT.strftime("%Y-%m-%d %H:%M:%S")) + " - " + base + "\n" + logs.read()+"\n")
    CompleteRecPostLog.close()
except:
    print("HAHA")
    SendEmail("Database Maintenance Script Failed", "Script failed at writing complete logs and was stopped" + "\n\n" + traceback.format_exc())
    arcpy.AcceptConnections(DatabaseConnections, True)
    exit()

