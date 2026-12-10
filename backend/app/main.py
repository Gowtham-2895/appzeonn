from datetime import date, datetime, timedelta
from enum import Enum
import os
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field, field_validator
from dotenv import load_dotenv
from sqlalchemy import create_engine, String, Integer, Date, DateTime, ForeignKey, Text, Boolean, Table, Column, select, func, or_
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, Session, selectinload

load_dotenv()
DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./zeon.db'); SECRET=os.getenv('SECRET_KEY','change-this-in-production'); ALGO='HS256'
engine=create_engine(DATABASE_URL, connect_args={'check_same_thread':False} if DATABASE_URL.startswith('sqlite') else {})
SessionLocal=sessionmaker(bind=engine,autocommit=False,autoflush=False)
class Base(DeclarativeBase): pass
members=Table('project_members',Base.metadata,Column('project_id',ForeignKey('projects.id',ondelete='CASCADE'),primary_key=True),Column('user_id',ForeignKey('users.id',ondelete='CASCADE'),primary_key=True))
class User(Base):
    __tablename__='users'; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(120)); email:Mapped[str]=mapped_column(String(200),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255)); role:Mapped[str]=mapped_column(String(30),default='developer',index=True); is_active:Mapped[bool]=mapped_column(Boolean,default=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    projects=relationship('Project',secondary=members,back_populates='developers')
class Project(Base):
    __tablename__='projects'; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(160),index=True); description:Mapped[str]=mapped_column(Text,default=''); status:Mapped[str]=mapped_column(String(30),default='Planning',index=True); start_date:Mapped[date]=mapped_column(Date); end_date:Mapped[date]=mapped_column(Date); manager_id:Mapped[int]=mapped_column(ForeignKey('users.id')); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    manager=relationship('User',foreign_keys=[manager_id]); developers=relationship('User',secondary=members,back_populates='projects'); tasks=relationship('Task',back_populates='project',cascade='all, delete-orphan')
class Task(Base):
    __tablename__='tasks'; id:Mapped[int]=mapped_column(primary_key=True); title:Mapped[str]=mapped_column(String(180),index=True); description:Mapped[str]=mapped_column(Text,default=''); project_id:Mapped[int]=mapped_column(ForeignKey('projects.id',ondelete='CASCADE'),index=True); assignee_id:Mapped[Optional[int]]=mapped_column(ForeignKey('users.id'),nullable=True,index=True); created_by:Mapped[int]=mapped_column(ForeignKey('users.id')); priority:Mapped[str]=mapped_column(String(20),default='Medium',index=True); status:Mapped[str]=mapped_column(String(20),default='Pending',index=True); start_date:Mapped[date]=mapped_column(Date); due_date:Mapped[date]=mapped_column(Date,index=True); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow); updated_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow,onupdate=datetime.utcnow)
    project=relationship('Project',back_populates='tasks'); assignee=relationship('User',foreign_keys=[assignee_id]); comments=relationship('Comment',cascade='all, delete-orphan')
class Comment(Base):
    __tablename__='comments'; id:Mapped[int]=mapped_column(primary_key=True); task_id:Mapped[int]=mapped_column(ForeignKey('tasks.id',ondelete='CASCADE'),index=True); user_id:Mapped[int]=mapped_column(ForeignKey('users.id')); content:Mapped[str]=mapped_column(Text); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow); user=relationship('User')
class Activity(Base):
    __tablename__='activity_logs'; id:Mapped[int]=mapped_column(primary_key=True); task_id:Mapped[Optional[int]]=mapped_column(ForeignKey('tasks.id',ondelete='CASCADE'),nullable=True,index=True); user_id:Mapped[int]=mapped_column(ForeignKey('users.id')); action:Mapped[str]=mapped_column(String(50)); old_value:Mapped[str]=mapped_column(String(100),default=''); new_value:Mapped[str]=mapped_column(String(100),default=''); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow); user=relationship('User')

pwd=CryptContext(schemes=['bcrypt'],deprecated='auto'); bearer=HTTPBearer(auto_error=False)
def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def user_out(u): return {'id':u.id,'name':u.name,'email':u.email,'role':u.role,'is_active':u.is_active}
def token_for(u): return jwt.encode({'sub':str(u.id),'exp':datetime.utcnow()+timedelta(minutes=int(os.getenv('ACCESS_TOKEN_EXPIRE_MINUTES','720')))},SECRET,algorithm=ALGO)
def current(creds:HTTPAuthorizationCredentials=Depends(bearer),s:Session=Depends(db)):
    if not creds: raise HTTPException(401,'Authentication required')
    try: uid=int(jwt.decode(creds.credentials,SECRET,algorithms=[ALGO])['sub'])
    except (JWTError,ValueError,KeyError): raise HTTPException(401,'Invalid or expired token')
    u=s.get(User,uid)
    if not u or not u.is_active: raise HTTPException(401,'Account inactive')
    return u
def roles(*allowed):
    def dep(u=Depends(current)):
        if u.role not in allowed: raise HTTPException(403,'Insufficient permissions')
        return u
    return dep
def project_access(p,u,write=False):
    if u.role=='admin': return True
    if u.role=='project_manager': return p.manager_id==u.id
    return any(x.id==u.id for x in p.developers)
def task_access(t,u,write=False):
    return u.role=='admin' or (u.role=='project_manager' and t.project.manager_id==u.id) or (u.role=='developer' and t.assignee_id==u.id)
def log(s,t,u,action,old='',new=''): s.add(Activity(task_id=t.id if t else None,user_id=u.id,action=action,old_value=old,new_value=new))

class Register(BaseModel): name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=8); role:Optional[str]=None
class Login(BaseModel): email:EmailStr; password:str
class ProjectIn(BaseModel): name:str=Field(min_length=2,max_length=160); description:str=''; status:str='Planning'; start_date:date; end_date:date; manager_id:int
class TaskIn(BaseModel): title:str=Field(min_length=2,max_length=180); description:str=''; project_id:int; assignee_id:Optional[int]=None; priority:str='Medium'; status:str='Pending'; start_date:date; due_date:date
class StatusIn(BaseModel): status:str
class CommentIn(BaseModel): content:str=Field(min_length=1,max_length=2000)
class UserIn(BaseModel): name:str; email:EmailStr; password:str=Field(min_length=8); role:str='developer'

def validate_dates(a,b):
    if b<a: raise HTTPException(422,'end/due date must be on or after start date')

def serialize_project(p): return {'id':p.id,'name':p.name,'description':p.description,'status':p.status,'start_date':str(p.start_date),'end_date':str(p.end_date),'manager':user_out(p.manager),'developers':[user_out(x) for x in p.developers],'task_count':len(p.tasks)}
def serialize_task(t): return {'id':t.id,'title':t.title,'description':t.description,'project_id':t.project_id,'project_name':t.project.name,'assignee':user_out(t.assignee) if t.assignee else None,'priority':t.priority,'status':t.status,'start_date':str(t.start_date),'due_date':str(t.due_date),'created_at':t.created_at.isoformat(),'updated_at':t.updated_at.isoformat(),'overdue':t.due_date<date.today() and t.status!='Completed'}

app=FastAPI(title='ΖΞΟΝ API',version='1.0.0'); app.add_middleware(CORSMiddleware,allow_origins=[os.getenv('FRONTEND_URL','http://localhost:3000')],allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
@app.on_event('startup')
def startup():
    Base.metadata.create_all(engine); seed()
@app.get('/health')
def health(): return {'status':'ok'}
@app.post('/api/v1/auth/register',status_code=201)
def register(x:Register,s:Session=Depends(db)):
    if s.scalar(select(User).where(User.email==x.email)): raise HTTPException(409,'Email already registered')
    if not any(c.isalpha() for c in x.password) or not any(c.isdigit() for c in x.password): raise HTTPException(422,'Password must contain a letter and a number')
    u=User(name=x.name.strip(),email=x.email,password_hash=pwd.hash(x.password),role='developer'); s.add(u); s.commit(); s.refresh(u); return {'access_token':token_for(u),'token_type':'bearer','user':user_out(u)}
@app.post('/api/v1/auth/login')
def login(x:Login,s:Session=Depends(db)):
    u=s.scalar(select(User).where(User.email==x.email))
    if not u or not pwd.verify(x.password,u.password_hash): raise HTTPException(401,'Invalid email or password')
    return {'access_token':token_for(u),'token_type':'bearer','user':user_out(u)}
@app.get('/api/v1/auth/me')
def me(u=Depends(current)): return user_out(u)
@app.get('/api/v1/users')
def users(search:str='',role:str='',u=Depends(roles('admin')),s:Session=Depends(db)):
    q=select(User).order_by(User.name)
    if search:q=q.where(or_(User.name.ilike(f'%{search}%'),User.email.ilike(f'%{search}%')))
    if role:q=q.where(User.role==role)
    return [user_out(x) for x in s.scalars(q).all()]
@app.post('/api/v1/users',status_code=201)
def create_user(x:UserIn,u=Depends(roles('admin')),s:Session=Depends(db)):
    if s.scalar(select(User).where(User.email==x.email)):raise HTTPException(409,'Email already registered')
    if x.role not in ('admin','project_manager','developer'):raise HTTPException(422,'Invalid role')
    n=User(name=x.name,email=x.email,password_hash=pwd.hash(x.password),role=x.role);s.add(n);s.commit();s.refresh(n);return user_out(n)
@app.get('/api/v1/users/developers')
def developers(u=Depends(roles('admin','project_manager')),s:Session=Depends(db)): return [user_out(x) for x in s.scalars(select(User).where(User.role=='developer',User.is_active==True)).all()]
@app.get('/api/v1/projects')
def projects(search:str='',status_filter:str='',u=Depends(current),s:Session=Depends(db)):
    q=select(Project).options(selectinload(Project.manager),selectinload(Project.developers),selectinload(Project.tasks)).order_by(Project.created_at.desc())
    rows=s.scalars(q).all(); rows=[p for p in rows if project_access(p,u)]
    if search: rows=[p for p in rows if search.lower() in p.name.lower()]
    if status_filter: rows=[p for p in rows if p.status==status_filter]
    return [serialize_project(p) for p in rows]
@app.post('/api/v1/projects',status_code=201)
def create_project(x:ProjectIn,u=Depends(roles('admin')),s:Session=Depends(db)):
    validate_dates(x.start_date,x.end_date);m=s.get(User,x.manager_id)
    if not m or m.role!='project_manager':raise HTTPException(422,'Valid project manager required')
    p=Project(**x.model_dump());s.add(p);s.commit();s.refresh(p);return serialize_project(s.scalar(select(Project).options(selectinload(Project.manager),selectinload(Project.developers),selectinload(Project.tasks)).where(Project.id==p.id)))
@app.get('/api/v1/projects/{pid}')
def get_project(pid:int,u=Depends(current),s:Session=Depends(db)):
    p=s.scalar(select(Project).options(selectinload(Project.manager),selectinload(Project.developers),selectinload(Project.tasks)).where(Project.id==pid))
    if not p:raise HTTPException(404,'Project not found')
    if not project_access(p,u):raise HTTPException(403,'Project access denied')
    return serialize_project(p)
@app.put('/api/v1/projects/{pid}')
def update_project(pid:int,x:ProjectIn,u=Depends(roles('admin')),s:Session=Depends(db)):
    p=s.get(Project,pid)
    if not p:raise HTTPException(404,'Project not found')
    validate_dates(x.start_date,x.end_date)
    for k,v in x.model_dump().items():setattr(p,k,v)
    s.commit();return serialize_project(s.scalar(select(Project).options(selectinload(Project.manager),selectinload(Project.developers),selectinload(Project.tasks)).where(Project.id==pid)))
@app.delete('/api/v1/projects/{pid}',status_code=204)
def delete_project(pid:int,u=Depends(roles('admin')),s:Session=Depends(db)):
    p=s.get(Project,pid)
    if not p:raise HTTPException(404,'Project not found')
    s.delete(p);s.commit()
@app.post('/api/v1/projects/{pid}/members/{uid}')
def add_member(pid:int,uid:int,u=Depends(roles('admin','project_manager')),s:Session=Depends(db)):
    p=s.get(Project,pid);d=s.get(User,uid)
    if not p or not project_access(p,u,True):raise HTTPException(403,'Project access denied')
    if not d or d.role!='developer':raise HTTPException(422,'Developer required')
    if d not in p.developers:p.developers.append(d);s.commit()
    return serialize_project(s.scalar(select(Project).options(selectinload(Project.manager),selectinload(Project.developers),selectinload(Project.tasks)).where(Project.id==pid)))
@app.get('/api/v1/tasks')
def tasks(search:str='',status_filter:str='',priority:str='',project_id:int|None=None,overdue:bool=False,u=Depends(current),s:Session=Depends(db)):
    rows=s.scalars(select(Task).options(selectinload(Task.project).selectinload(Project.manager),selectinload(Task.assignee)).order_by(Task.due_date)).all();rows=[t for t in rows if task_access(t,u) or (u.role=='developer' and project_access(t.project,u))]
    if search:rows=[t for t in rows if search.lower() in t.title.lower()]
    if status_filter:rows=[t for t in rows if t.status==status_filter]
    if priority:rows=[t for t in rows if t.priority==priority]
    if project_id:rows=[t for t in rows if t.project_id==project_id]
    if overdue:rows=[t for t in rows if t.due_date<date.today() and t.status!='Completed']
    return [serialize_task(t) for t in rows]
@app.post('/api/v1/tasks',status_code=201)
def create_task(x:TaskIn,u=Depends(roles('admin','project_manager')),s:Session=Depends(db)):
    validate_dates(x.start_date,x.due_date);p=s.get(Project,x.project_id)
    if not p or not project_access(p,u,True):raise HTTPException(403,'Project access denied')
    if x.priority not in ('Low','Medium','High','Critical') or x.status not in ('Pending','In Progress','In Review','Completed'):raise HTTPException(422,'Invalid task enum')
    t=Task(**x.model_dump(),created_by=u.id);s.add(t);s.flush();log(s,t,u,'task_created',new=t.title);s.commit();s.refresh(t);return serialize_task(s.scalar(select(Task).options(selectinload(Task.project),selectinload(Task.assignee)).where(Task.id==t.id)))
@app.get('/api/v1/tasks/{tid}')
def get_task(tid:int,u=Depends(current),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project),selectinload(Task.assignee)).where(Task.id==tid))
    if not t or not task_access(t,u):raise HTTPException(404,'Task not found')
    return serialize_task(t)
@app.patch('/api/v1/tasks/{tid}/status')
def status_task(tid:int,x:StatusIn,u=Depends(current),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project)).where(Task.id==tid))
    if not t or not task_access(t,u,True):raise HTTPException(403,'Task access denied')
    allowed=('Pending','In Progress','In Review','Completed')
    if x.status not in allowed:raise HTTPException(422,'Invalid status')
    if u.role=='developer' and x.status not in ('Pending','In Progress','In Review'):raise HTTPException(403,'Developers cannot complete tasks')
    old=t.status;t.status=x.status;log(s,t,u,'status_changed',old,x.status);s.commit();return serialize_task(s.scalar(select(Task).options(selectinload(Task.project),selectinload(Task.assignee)).where(Task.id==tid)))
@app.put('/api/v1/tasks/{tid}')
def update_task(tid:int,x:TaskIn,u=Depends(roles('admin','project_manager')),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project)).where(Task.id==tid))
    if not t or not task_access(t,u,True):raise HTTPException(403,'Task access denied')
    validate_dates(x.start_date,x.due_date)
    for k,v in x.model_dump().items():setattr(t,k,v)
    log(s,t,u,'task_updated');s.commit();return serialize_task(s.scalar(select(Task).options(selectinload(Task.project),selectinload(Task.assignee)).where(Task.id==tid)))
@app.delete('/api/v1/tasks/{tid}',status_code=204)
def delete_task(tid:int,u=Depends(roles('admin','project_manager')),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project)).where(Task.id==tid))
    if not t or not task_access(t,u,True):raise HTTPException(403,'Task access denied')
    s.delete(t);s.commit()
@app.get('/api/v1/tasks/{tid}/comments')
def comments(tid:int,u=Depends(current),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project)).where(Task.id==tid))
    if not t or not task_access(t,u):raise HTTPException(404,'Task not found')
    return [{'id':c.id,'content':c.content,'user':user_out(c.user),'created_at':c.created_at.isoformat()} for c in s.scalars(select(Comment).options(selectinload(Comment.user)).where(Comment.task_id==tid).order_by(Comment.created_at)).all()]
@app.post('/api/v1/tasks/{tid}/comments',status_code=201)
def add_comment(tid:int,x:CommentIn,u=Depends(current),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project)).where(Task.id==tid))
    if not t or not task_access(t,u):raise HTTPException(403,'Task access denied')
    c=Comment(task_id=tid,user_id=u.id,content=x.content.strip());s.add(c);log(s,t,u,'comment_added',new=x.content[:90]);s.commit();s.refresh(c);return {'id':c.id,'content':c.content,'user':user_out(u),'created_at':c.created_at.isoformat()}
@app.get('/api/v1/tasks/{tid}/activity')
def activity(tid:int,u=Depends(current),s:Session=Depends(db)):
    t=s.scalar(select(Task).options(selectinload(Task.project)).where(Task.id==tid))
    if not t or not task_access(t,u):raise HTTPException(404,'Task not found')
    return [{'id':a.id,'action':a.action,'old_value':a.old_value,'new_value':a.new_value,'user':user_out(a.user),'created_at':a.created_at.isoformat()} for a in s.scalars(select(Activity).options(selectinload(Activity.user)).where(Activity.task_id==tid).order_by(Activity.created_at.desc())).all()]

def dashboard_data(u,s):
    ps=s.scalars(select(Project).options(selectinload(Project.tasks))).all(); ps=[p for p in ps if project_access(p,u)]
    ts=[t for p in ps for t in p.tasks]; by_status={x:sum(t.status==x for t in ts) for x in ('Pending','In Progress','In Review','Completed')}; by_priority={x:sum(t.priority==x for t in ts) for x in ('Low','Medium','High','Critical')}
    return {'projects':len(ps),'tasks':len(ts),'by_status':by_status,'by_priority':by_priority,'overdue':sum(t.due_date<date.today() and t.status!='Completed' for t in ts),'completion_percent':round((by_status['Completed']/len(ts))*100) if ts else 0,'recent_tasks':[serialize_task(t) for t in sorted(ts,key=lambda x:x.updated_at,reverse=True)[:6]]}
@app.get('/api/v1/dashboard')
def dashboard(u=Depends(current),s:Session=Depends(db)):return dashboard_data(u,s)

def seed():
    s=SessionLocal()
    if s.scalar(select(User)):s.close();return
    admin=User(name='Ari Stone',email='admin@example.com',password_hash=pwd.hash('Admin@123'),role='admin');pm=User(name='Mina Cole',email='pm@example.com',password_hash=pwd.hash('Manager@123'),role='project_manager');pm2=User(name='Jon Bell',email='pm2@example.com',password_hash=pwd.hash('Manager@123'),role='project_manager');devs=[User(name=n,email=e,password_hash=pwd.hash('Dev@12345'),role='developer') for n,e in [('Rhea Shah','rhea@example.com'),('Noah Kim','noah@example.com'),('Ivy Chen','ivy@example.com'),('Sam Reed','sam@example.com')]];s.add_all([admin,pm,pm2,*devs]);s.flush(); today=date.today(); projects=[]
    for name,desc,manager,status in [('Launch Control','Customer-facing release workspace',pm,'Active'),('Atlas Mobile','Cross-platform mobile migration',pm,'Planning'),('Signal Ops','Internal observability program',pm2,'On Hold')]:
        p=Project(name=name,description=desc,manager_id=manager.id,status=status,start_date=today-timedelta(days=28),end_date=today+timedelta(days=35));p.developers.extend(devs[:3] if manager==pm else devs[2:]);s.add(p);projects.append(p)
    s.flush(); statuses=['Pending','In Progress','In Review','Completed']; priorities=['Low','Medium','High','Critical']
    for i in range(18):
        p=projects[i%3];t=Task(title=['Map onboarding flow','Refactor API gateway','Polish release notes','Add audit events','Tune query indexes'][i%5],description='Seed task for the ΖΞΟΝ workspace.',project_id=p.id,assignee_id=devs[i%4].id,created_by=p.manager_id,priority=priorities[i%4],status=statuses[i%4],start_date=today-timedelta(days=10+i),due_date=today-timedelta(days=3) if i%6==0 else today+timedelta(days=(i%9)+1));s.add(t)
    s.commit();s.close()
