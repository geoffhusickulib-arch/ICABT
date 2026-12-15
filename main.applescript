on run
	set appPath to POSIX path of (path to me)
	set resDir to appPath & "Contents/Resources"
	set parentDir to do shell script "dirname " & quoted form of appPath
	try
		do shell script "lsof -ti:8765 2>/dev/null | xargs kill -9 2>/dev/null; true"
	end try
	try
		do shell script "cd " & quoted form of parentDir & " && nohup /usr/bin/python3 server.py > /tmp/icabt_server.log 2>&1 &"
	end try
end run

on reopen
	open location "http://localhost:8765"
end reopen

on idle
	return 30
end idle

on quit
	try
		do shell script "lsof -ti:8765 2>/dev/null | xargs kill -15 2>/dev/null; sleep 0.2; lsof -ti:8765 2>/dev/null | xargs kill -9 2>/dev/null; true"
	end try
	continue quit
end quit
